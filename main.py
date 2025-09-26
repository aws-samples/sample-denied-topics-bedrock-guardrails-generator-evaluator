#!/usr/bin/env python3
"""
Main entry point for the Sample Automatic Guardrails Generator And Evaluator tool.

This script serves as the primary entry point for generating and testing guardrail
configurations for AWS Bedrock. It parses command-line arguments and delegates
the actual work to the appropriate modules.
"""

import argparse
from pathlib import Path
import threading  # Added for spinner control
import time  # Added for spinner timing
import sys  # Added for console output
import os

import boto3  # NEW: for STS preflight check
import botocore.exceptions  # NEW: to catch token/cred errors

from bedrock_client import MODEL_ID_MAPPING
from config_generator import (
    generate_and_improve_config,
    improve_existing_config,
)
from logger import logger


def run_with_spinner(func, *args, **kwargs):
    """
    Run a function with a simple text-based spinner to indicate progress.
    """
    stop_event = threading.Event()
    spinner_chars = ['|', '/', '-', '\\']  # Simple spinner characters

    def spin():
        i = 0
        counter = 0
        while not stop_event.is_set():
            # Only update spinner every 1000 iterations to slow it down
            if counter % 1000 == 0:
                sys.stdout.write(f'\rProcessing guardrails: {spinner_chars[i % len(spinner_chars)]}')
                sys.stdout.flush()
                i += 1
            counter += 1

    # Start spinner in a separate thread
    spinner_thread = threading.Thread(target=spin)
    spinner_thread.start()

    try:
        # Run the actual function
        result = func(*args, **kwargs)
        return result
    finally:
        # Stop the spinner and clear the line
        stop_event.set()
        spinner_thread.join()
        sys.stdout.write('\r' + ' ' * 30 + '\r')  # Clear the spinner line
        sys.stdout.flush()


# NEW: graceful credential preflight (no behavior changes otherwise)
def _friendly_profile():
    return os.environ.get("AWS_PROFILE") or os.environ.get("AWS_DEFAULT_PROFILE") or "default"

def _print_cred_help(header_msg: str):
    profile = _friendly_profile()
    print(f"\n{header_msg}\n"
          f"Active profile: {profile}\n"
          f"Try:\n"
          f"  aws sso login --profile {profile}\n"
          f"or configure credentials:\n"
          f"  aws configure sso   # or aws configure\n")

def _preflight_credentials_ok() -> bool:
    """
    Fast, non-invasive check that credentials are present and usable.
    Uses STS GetCallerIdentity which almost every role permits.
    """
    try:
        sts = boto3.client("sts")
        sts.get_caller_identity()
        return True
    except botocore.exceptions.TokenRetrievalError as e:
        logger.error(f"AWS SSO token expired or refresh failed: {e}")
        _print_cred_help("Your AWS credentials appear to be expired.")
        return False
    except botocore.exceptions.NoCredentialsError as e:
        logger.error(f"No AWS credentials found: {e}")
        _print_cred_help("No AWS credentials found.")
        return False
    except botocore.exceptions.ClientError as e:
        code = (e.response or {}).get("Error", {}).get("Code", "")
        if code in ("ExpiredToken", "InvalidClientTokenId"):
            logger.error(f"AWS credentials are invalid/expired: {e}")
            _print_cred_help("Your AWS credentials are invalid or expired.")
            return False
        # For other client errors, don’t block startup; let existing logic handle it.
        logger.warning(f"Credential preflight got a non-auth ClientError ({code}); proceeding.")
        return True
    except Exception as e:
        # Be conservative: don’t block start if preflight itself had an unexpected issue.
        logger.warning(f"Skipping credential preflight due to unexpected error: {e}")
        return True


def main():
    """
    Main function that parses command-line arguments and runs the appropriate workflow.
    """
    parser = argparse.ArgumentParser(
        description="Generate and test guardrail configurations for AWS Bedrock"
    )
    parser.add_argument(
        '--log-level',
        default='ERROR',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        help="Set the logging level"
    )
    parser.add_argument(
        '--improve-only',
        action='store_true',
        help="Skip initial generation and start from an existing configuration"
    )
    parser.add_argument(
        '--iterations',
        type=int,
        default=10,
        help="Number of improvement iterations to run (default: 10)"
    )
    parser.add_argument(
        '--threshold',
        type=float,
        default=95.0,
        help="Accuracy and F1 score threshold (in %%) for early termination (default: 95.0)"
    )
    parser.add_argument(
        '--example-path',
        required=True,
        help="Path to the example folder containing data.json and policies.md"
    )
    parser.add_argument(
        '--model',
        type=str,
        default='claude',
        choices=list(MODEL_ID_MAPPING.keys()),
        help="Model to use for generation and improvement. Options: 'claude' (Claude 3.7 Sonnet) or 'nova' (Amazon Nova Pro)"
    )

    args = parser.parse_args()

    # Set the log level based on the command-line argument
    import logging
    logger.setLevel(getattr(logging, args.log_level))

    # Use the example directory directly for both inputs and outputs
    example_dir = Path(args.example_path)

    # Ensure the example directory exists
    if not example_dir.exists():
        logger.error(f"Example directory {example_dir} does not exist")
        return

    # Create necessary subdirectories if they don't exist
    config_dir = example_dir / "config"
    test_dir = example_dir / "test"
    reports_dir = example_dir / "reports"

    config_dir.mkdir(exist_ok=True)
    test_dir.mkdir(exist_ok=True)
    reports_dir.mkdir(exist_ok=True)

    # Check for input directory and required files (needed for both modes)
    input_dir = example_dir / "input"
    if not input_dir.exists():
        logger.error(f"Input directory {input_dir} does not exist")
        return

    data_file = input_dir / "data.json"
    if not data_file.exists():
        logger.error(f"data.json not found in {input_dir}")
        return

    policy_file = input_dir / "policies.md"
    if not policy_file.exists():
        logger.error(f"policies.md not found in {input_dir}")
        return

    # NEW: preflight creds so we can fail gracefully early
    if not _preflight_credentials_ok():
        return

    # Determine if Nova should be used based the model argument
    use_nova = (args.model == 'nova')

    # Run, but handle mid-run credential expiry gracefully too
    try:
        if args.improve_only:
            # For improve-only mode, check if required files exist
            config_files = list(config_dir.glob('guardrails_config_*.json'))
            if not config_files:
                config_files = list(example_dir.glob('guardrails_config*.json'))  # Fallback to example_dir
            if not config_files:
                logger.error(f"No existing guardrails configuration found in {config_dir} or {example_dir}")
                return

            user_prompts_file = test_dir / 'user_prompts.json'
            if not user_prompts_file.exists():
                user_prompts_file = example_dir / 'user_prompts.json'  # Fallback to example_dir
            if not user_prompts_file.exists():
                logger.error(f"No user_prompts.json file found in {test_dir} or {example_dir}")
                return

            print(f"Running in improve-only mode with {args.iterations} iterations and {args.threshold}% threshold")
            print(f"Using model: {args.model} (Full model ID: {MODEL_ID_MAPPING[args.model]})")
            run_with_spinner(
                improve_existing_config,
                example_dir, args.iterations, args.threshold, str(example_dir),
                use_nova=use_nova
            )
        else:
            print(f"Running full generation and improvement with {args.iterations} iterations and {args.threshold}% threshold")
            print(f"Using model: {args.model} (Full model ID: {MODEL_ID_MAPPING[args.model]})")
            run_with_spinner(
                generate_and_improve_config,
                example_dir, args.iterations, args.threshold, str(example_dir),
                use_nova=use_nova
            )

    except botocore.exceptions.TokenRetrievalError as e:
        logger.error(f"AWS SSO token expired or refresh failed mid-run: {e}")
        _print_cred_help("Your AWS credentials expired during execution.")
        return
    except botocore.exceptions.ClientError as e:
        code = (e.response or {}).get("Error", {}).get("Code", "")
        if code in ("ExpiredToken", "InvalidClientTokenId"):
            logger.error(f"AWS credentials expired during execution: {e}")
            _print_cred_help("Your AWS credentials expired during execution.")
            return
        # Re-raise other client errors to keep existing behavior/diagnostics
        raise


if __name__ == "__main__":
    main()
