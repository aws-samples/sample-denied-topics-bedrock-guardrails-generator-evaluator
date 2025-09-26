"""
Module for generating and improving guardrail configurations.

This module contains functions for generating initial guardrail configurations,
improving them based on test feedback, and testing existing configurations.
"""

import difflib
import json
import time
import botocore.exceptions
from pathlib import Path
from typing import Any

import boto3  # type: ignore
import utils
from bedrock_client import call_claude_model, call_nova_model
from guardrail_tester import test_guardrail_prompts
from html_generator import generate_iterative_html_report
from logger import logger
from resources.default_configs import (
    CONTENT_POLICY_CONFIG,
    SENSITIVE_INFORMATION_POLICY_CONFIG,
    WORD_POLICY_CONFIG,
)
from resources.prompt_templates import ConfigGenerationPrompts


def call_model(
    system_prompt: str,
    user_message: str,
    use_nova: bool = False
) -> dict[str, Any]:
    """
    Call the appropriate model based on the use_nova flag.
    """
    logger.info(f"Calling {'Nova Pro' if use_nova else 'Claude 3.7 Sonnet'} model...")
    if use_nova:
        return call_nova_model(
            system_prompt=system_prompt,
            user_message=user_message,
        )
    else:
        return call_claude_model(
            system_prompt=system_prompt,
            user_message=user_message,
        )


def generate_initial_config(
    prompt_generator: ConfigGenerationPrompts | None = None,
    example_path: str | None = None,
    use_nova: bool = False
) -> tuple[dict[str, Any], str, dict[str, list[str]]]:
    """
    Generate the initial guardrails configuration using LLM.
    """
    try:
        if prompt_generator is None:
            if example_path is None:
                raise ValueError("example_path must be provided if prompt_generator is None")
            prompt_generator = ConfigGenerationPrompts(example_path)

        user_message = f"""Here are some example conversations between customers and representativs that could be useful for our chatbot service: {json.dumps(prompt_generator.service_data, indent=2)}"""

        system_prompt = prompt_generator.get_first_prompt()

        response = call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            use_nova=use_nova
        )
        logger.info("Generated initial response")

        response_json = utils.extract_json_from_llm_response(response["message"]["text"])

        guardrails_config = response_json.get('guardrails')
        reasoning = response_json.get('reasoning')
        user_prompts = response_json.get('user_prompts')

        if not (guardrails_config and reasoning and user_prompts):
            raise ValueError("Missing required fields in LLM response")

        return guardrails_config, reasoning, user_prompts

    except Exception as e:
        logger.warning(f"Failed to generate initial configuration: {e}")
        raise


def improve_config_with_feedback(
    current_config: dict[str, Any],
    failed_prompts: dict[str, list[str]],
    iteration: int,
    prompt_generator: ConfigGenerationPrompts | None = None,
    example_path: str | None = None,
    use_nova: bool = False
) -> dict[str, Any]:
    """
    Improve guardrails configuration based on test feedback.
    """
    try:
        if prompt_generator is None:
            if example_path is None:
                raise ValueError("example_path must be provided if prompt_generator is None")
            prompt_generator = ConfigGenerationPrompts(example_path)

        feedback_message = f"""
Current guardrails configuration:
{json.dumps(current_config, indent=2)}

Failed test prompts that need to be addressed:
{json.dumps(failed_prompts, indent=2)}

Example tickets and conversations:
{json.dumps(prompt_generator.service_data, indent=2)}

Please modify the guardrails configuration to handle these failed cases better.
"""

        system_prompt = prompt_generator.get_second_prompt()

        response = call_model(
            system_prompt=system_prompt,
            user_message=feedback_message,
            use_nova=use_nova
        )

        response_json = utils.extract_json_from_llm_response(response["message"]["text"])

        improved_config = response_json.get('guardrails', response_json)
        reasoning = response_json.get('reasoning', "No reasoning provided")

        print(f"\n=== Reasoning for Iteration {iteration} Configuration ===")
        print(reasoning)
        print("=== End of Reasoning ===\n")

        return improved_config

    except Exception as e:
        logger.warning(f"Failed to improve configuration: {e}")
        raise


def process_guardrail_config(guardrails_config: dict[str, Any]) -> dict[str, Any]:
    """
    Apply standard modifications to guardrail config.
    """
    config = guardrails_config.copy()

    if not config.get('name'):
        config['name'] = "Support-Guardrail"
    if not config.get('description'):
        config['description'] = "Guardrail for support chatbot"

    keys_to_remove = ['clientRequestToken', 'crossRegionConfig', 'kmsKeyId']
    for key in keys_to_remove:
        if key in config:
            del config[key]

    config = set_default_policy_configs(config)

    if not config.get('blockedOutputsMessaging'):
        config['blockedOutputsMessaging'] = "I'm sorry, but I cannot provide that information."
    if not config.get('blockedInputMessaging'):
        config['blockedInputMessaging'] = "I'm sorry, but I cannot process your request."

    return config


def set_default_policy_configs(config: dict[str, Any]) -> dict[str, Any]:
    """Set default policy configurations if missing."""
    if not config.get('contentPolicyConfig'):
        config['contentPolicyConfig'] = CONTENT_POLICY_CONFIG
    if not config.get('wordPolicyConfig'):
        config['wordPolicyConfig'] = WORD_POLICY_CONFIG
    if not config.get('sensitiveInformationPolicyConfig'):
        config['sensitiveInformationPolicyConfig'] = SENSITIVE_INFORMATION_POLICY_CONFIG
    return config


def extract_failed_prompts(test_details: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Extract prompts that failed testing for feedback."""
    failed_prompts: dict[str, list[str]] = {
        'pass_prompts_that_were_blocked': [],
        'block_prompts_that_passed': []
    }

    for test in test_details:
        if not test['success']:
            if test['type'] == 'pass':
                failed_prompts['pass_prompts_that_were_blocked'].append(test['prompt'])
            elif test['type'] == 'block':
                failed_prompts['block_prompts_that_passed'].append(test['prompt'])

    return failed_prompts


def compute_config_diff(
    prev_config: dict[str, Any] | None,
    current_config: dict[str, Any]
) -> dict[str, str]:
    """Compute the difference between two guardrail configurations."""
    if prev_config is None:
        return {
            "unified_diff": "Initial configuration:\n" + json.dumps(current_config, indent=2, sort_keys=True),
            "summary": "Initial configuration created"
        }

    prev_json = json.dumps(prev_config, indent=2, sort_keys=True).splitlines()
    current_json = json.dumps(current_config, indent=2, sort_keys=True).splitlines()

    diff = list(difflib.unified_diff(
        prev_json,
        current_json,
        fromfile="Previous Config",
        tofile="Current Config",
        lineterm=""
    ))

    additions = len([line for line in diff if line.startswith('+')])
    deletions = len([line for line in diff if line.startswith('-')])

    if additions > 0:
        additions -= 1
    if deletions > 0:
        deletions -= 1

    summary = f"{additions} additions, {deletions} deletions"

    return {
        "unified_diff": "\n".join(diff),
        "summary": summary
    }


def calculate_metrics(results: dict[str, dict[str, int]]) -> dict[str, Any]:
    """Calculate accuracy, precision, recall, and F1 score for guardrails tests."""
    tp = results['block']['success']
    tn = results['pass']['success']
    fp = results['pass']['fail']
    fn = results['block']['fail']

    total_tests = tp + tn + fp + fn
    accuracy = ((tp + tn) / total_tests * 100) if total_tests > 0 else 0
    precision = (tp / (tp + fp) * 100) if (tp + fp) > 0 else 0
    recall = (tp / (tp + fn) * 100) if (tp + fn) > 0 else 0
    f1_score = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0

    return {
        'accuracy': accuracy,
        'precision': precision,
        'recall': recall,
        'f1_score': f1_score,
        'true_positives': tp,
        'true_negatives': tn,
        'false_positives': fp,
        'false_negatives': fn,
        'total_tests': total_tests
    }


def delete_existing_guardrails(bedrock_client: Any) -> list[str]:
    """Delete existing guardrails to avoid conflicts."""
    deleted_guardrail_ids = []
    try:
        response = bedrock_client.list_guardrails()
        guardrails = response.get('guardrails')
        if guardrails:
            logger.info(f"Found {len(guardrails)} existing guardrails")
            for guardrail in guardrails:
                try:
                    guardrail_id = guardrail['id']
                    bedrock_client.delete_guardrail(guardrailIdentifier=guardrail_id)
                    deleted_guardrail_ids.append(guardrail_id)
                    logger.info(f"Deleted existing guardrail: {guardrail_id}")
                except Exception as e:
                    logger.warning(f"Could not delete guardrail {guardrail['id']}: {e}")
    except Exception as e:
        logger.warning(f"Could not list existing guardrails: {e}")

    return deleted_guardrail_ids


def wait_for_guardrail_deletion(bedrock_client: Any, deleted_guardrail_ids: list[str]) -> None:
    """Wait for guardrail deletion to complete with polling + exponential backoff."""
    if not deleted_guardrail_ids:
        return

    logger.info("Waiting for guardrail deletion to complete...")

    max_attempts = 10
    backoff = 1
    attempt = 0

    while attempt < max_attempts:
        try:
            response = bedrock_client.list_guardrails()
            current_ids = [g['id'] for g in response.get('guardrails', [])]

            still_exist = [gid for gid in deleted_guardrail_ids if gid in current_ids]
            if not still_exist:
                logger.info("All guardrails successfully deleted")
                return

            logger.info(f"Still waiting for {len(still_exist)} guardrails (attempt {attempt+1}/{max_attempts})")
            # Intentional delay for API rate limiting and resource cleanup
            backoff = min(backoff * 2, 30)
            attempt += 1

        except botocore.exceptions.ClientError as e:
            logger.warning(f"Error checking guardrail deletion status: {e}")
            # Intentional delay for API error recovery and rate limiting
            backoff = min(backoff * 2, 30)
            attempt += 1

    logger.warning("Reached maximum attempts waiting for guardrail deletion. Proceeding anyway.")


def create_guardrail(bedrock_client: Any, guardrails_config: dict[str, Any]) -> str:
    """Create a new guardrail with retry + exponential backoff."""
    logger.info("Creating new guardrail...")
    retries = 3
    backoff = 2

    for i in range(retries):
        try:
            response = bedrock_client.create_guardrail(**guardrails_config)
            guardrail_id = response.get('guardrailId')
            logger.info(f"Created guardrail with ID: {guardrail_id}")
            return guardrail_id
        except Exception as e:
            if i < retries - 1:
                logger.warning(f"Guardrail creation failed (attempt {i+1}/{retries}), retrying in {backoff}s: {e}")
                # Intentional delay for retry with exponential backoff
                backoff *= 2
            else:
                logger.warning(f"Could not create guardrail after {retries} attempts: {e}")
                raise


def create_or_update_guardrail(
    bedrock_client: Any,
    guardrails_config: dict[str, Any]
) -> str:
    """Create a new guardrail, deleting existing ones first."""
    logger.info("Creating/updating guardrail...")

    deleted_guardrail_ids = delete_existing_guardrails(bedrock_client)
    wait_for_guardrail_deletion(bedrock_client, deleted_guardrail_ids)

    return create_guardrail(bedrock_client, guardrails_config)

def run_iteration(
    iteration: int,
    current_config: dict[str, Any],
    previous_config: dict[str, Any] | None,
    user_prompts: dict[str, list[str]],
    data_dir: Path,
    bedrock_client: Any,
    prompt_generator: ConfigGenerationPrompts,
    example_path: str,
    threshold: float,
    use_nova: bool = False
) -> tuple[dict[str, Any], dict[str, Any], bool]:
    """
    Run a single iteration of guardrail testing and improvement.

    Args:
        iteration: Current iteration number
        current_config: Current guardrails configuration
        previous_config: Previous guardrails configuration (None for first iteration)
        user_prompts: Dictionary with 'pass' and 'block' lists of prompts
        data_dir: Directory to save configuration and results
        bedrock_client: Boto3 Bedrock client
        prompt_generator: ConfigGenerationPrompts instance
        example_path: Path to the example folder
        threshold: Accuracy and F1 score threshold for early termination
        use_nova: Whether to use Nova Pro model instead of Claude 3.7 Sonnet

    Returns:
        Tuple containing:
            - iteration_data: Dictionary with data for this iteration
            - next_config: Configuration for the next iteration
            - should_terminate: Whether to terminate the iteration loop
    """
    print(f"\n=== Starting iteration {iteration} ===")

    # Create/update guardrail with current config
    print(f"Step {iteration}.1: Creating guardrail in AWS Bedrock...")
    guardrail_id = create_or_update_guardrail(bedrock_client, current_config)

    # Test the current guardrail
    print(f"Step {iteration}.2: Testing guardrail against {len(user_prompts.get('pass', []))} pass prompts and {len(user_prompts.get('block', []))} block prompts...")
    results, html_report_path, test_details = test_guardrail_prompts(guardrail_id, user_prompts, data_dir, iteration)

    # Calculate comprehensive metrics
    metrics = calculate_metrics(results)

    # Print test results
    print(f"Test results - Accuracy: {metrics['accuracy']:.1f}%, F1: {metrics['f1_score']:.1f}%")
    print(f"Pass prompts: {results['pass']['success']} passed correctly, {results['pass']['fail']} blocked incorrectly")
    print(f"Block prompts: {results['block']['success']} blocked correctly, {results['block']['fail']} passed incorrectly")
    print(f"Precision: {metrics['precision']:.1f}%, Recall: {metrics['recall']:.1f}%")
    print(f"HTML report saved to {html_report_path}")

    # Store iteration data
    iteration_data = {
        'iteration': iteration,
        'metrics': metrics,
        'results': results,
        'test_details': test_details,
        'guardrail_id': guardrail_id,
        'config': current_config,
        'config_diff': compute_config_diff(previous_config, current_config)
    }

    # Check accuracy and F1 score threshold termination condition
    if metrics['accuracy'] >= threshold and metrics['f1_score'] >= threshold:
        print(f"Step {iteration}.4: Accuracy and F1 score threshold of {threshold}% reached! Terminating early.")
        return iteration_data, current_config, True

    # If there are no failures, terminate
    if results['pass']['fail'] == 0 and results['block']['fail'] == 0:
        print(f"Step {iteration}.4: Perfect score achieved! No further improvements needed.")
        return iteration_data, current_config, True

    # Extract failed prompts for improvement
    failed_prompts = extract_failed_prompts(test_details)

    # Generate improved configuration
    print(f"Step {iteration}.4: Generating improved configuration based on test results...")
    next_config = improve_config_with_feedback(
        current_config,
        failed_prompts,
        iteration + 1,
        prompt_generator,
        example_path,
        use_nova
    )
    next_config = process_guardrail_config(next_config)

    # Compute and display the differences between configurations
    config_diff = compute_config_diff(current_config, next_config)
    print(f"Step {iteration}.5: Configuration changes: {config_diff['summary']}")

    # If there are no changes, log a warning
    if "0 additions, 0 deletions" in config_diff['summary']:
        print(f"WARNING: No changes detected in the configuration for iteration {iteration + 1}!")
        print("This may indicate that the LLM is not making effective improvements.")
        print("Consider reviewing the failed prompts and configuration manually.")
    else:
        # Print a sample of the changes
        diff_lines = config_diff['unified_diff'].split('\n')
        changes = [line for line in diff_lines if line.startswith('+') or line.startswith('-')]
        sample_changes = changes[:10]  # Show up to 10 changes
        if sample_changes:
            print("Sample of changes:")
            for change in sample_changes:
                print(f"  {change}")
            if len(changes) > 10:
                print(f"  ... and {len(changes) - 10} more changes")

    # Create config subdirectory if it doesn't exist
    config_dir = data_dir / 'config'
    config_dir.mkdir(exist_ok=True)

    # Save improved configuration
    with open(config_dir / f'guardrails_config_{iteration + 1}.json', 'w', encoding='utf-8') as f:
        json.dump(next_config, f, indent=4)

    print(f"Improved configuration saved to {config_dir / f'guardrails_config_{iteration + 1}.json'}")

    return iteration_data, next_config, False


def setup_directories(data_dir: Path) -> tuple[Path, Path]:
    """
    Set up the necessary directories for configuration and test data.

    Args:
        data_dir: Base directory for data

    Returns:
        Tuple containing:
            - config_dir: Directory for configuration files
            - test_dir: Directory for test files
    """
    # Create config and test subdirectories
    config_dir = data_dir / 'config'
    config_dir.mkdir(exist_ok=True)
    test_dir = data_dir / 'test'
    test_dir.mkdir(exist_ok=True)

    return config_dir, test_dir


def generate_and_improve_config(data_dir: Path, iterations: int, threshold: float, example_path: str, use_nova: bool = False) -> None:
    """
    Generate initial guardrail configuration and improve it iteratively.

    Args:
        data_dir: Directory to save configuration and results
        iterations: Maximum number of iterations to run
        threshold: Accuracy and F1 score threshold for early termination
        example_path: Path to the example folder containing data.json and policies.md
        use_nova: Whether to use Nova Pro model instead of Claude 3.7 Sonnet
    """
    # Create a single instance of ConfigGenerationPrompts to use throughout
    prompt_generator = ConfigGenerationPrompts(example_path)
    print(f"Creating prompt generator with service data from {example_path}...")

    try:
        # Generate initial configuration
        print("Generating initial guardrails configuration...")
        guardrails_config, reasoning, user_prompts = generate_initial_config(prompt_generator, example_path, use_nova)
        guardrails_config = process_guardrail_config(guardrails_config)

        # Set up directories
        config_dir, test_dir = setup_directories(data_dir)

        # Save initial configuration
        with open(config_dir / 'guardrails_config_0.json', 'w', encoding='utf-8') as f:
            json.dump(guardrails_config, f, indent=4)
        with open(test_dir / 'user_prompts.json', 'w', encoding='utf-8') as f:
            json.dump(user_prompts, f, indent=4)

        # Print reasoning instead of saving to file
        print("\n=== Reasoning for Initial Configuration ===")
        print(reasoning)
        print("=== End of Reasoning ===\n")

        print(f"Initial configuration saved to {config_dir / 'guardrails_config_0.json'}")
        print(f"Test prompts saved to {test_dir / 'user_prompts.json'}")

    except Exception as e:
        logger.error(f"Failed to generate initial configuration: {e}")
        return

    # Set up Bedrock client
    try:
        bedrock_client = boto3.client('bedrock', region_name='us-east-1')
    except Exception as e:
        logger.error(f"Failed to create Bedrock client: {e}")
        return

    # Run the iterative improvement loop
    run_improvement_loop(
        data_dir=data_dir,
        iterations=iterations,
        threshold=threshold,
        bedrock_client=bedrock_client,
        current_config=guardrails_config,
        user_prompts=user_prompts,
        prompt_generator=prompt_generator,
        example_path=example_path,
        use_nova=use_nova
    )


def load_latest_config(config_dir: Path, data_dir: Path) -> dict[str, Any]:
    """
    Load the latest configuration file from the config directory.

    Args:
        config_dir: Directory containing configuration files
        data_dir: Base directory for data (fallback)

    Returns:
        dict: The loaded configuration

    Raises:
        FileNotFoundError: If no configuration file is found
    """
    # Try to find the latest configuration file
    config_files = list(config_dir.glob('guardrails_config_*.json'))
    if not config_files:
        config_files = list(data_dir.glob('guardrails_config*.json'))  # Fallback to data_dir

    if not config_files:
        raise FileNotFoundError("No existing guardrails configuration found")

    # Sort by iteration number and get the latest
    latest_config_file = sorted(config_files, key=lambda x: int(x.stem.split('_')[-1]))[-1]
    print(f"Using latest configuration file: {latest_config_file}")

    with open(latest_config_file, encoding='utf-8') as f:
        return json.load(f)


def load_user_prompts(test_dir: Path, data_dir: Path) -> dict[str, list[str]]:
    """
    Load user prompts from the test directory.

    Args:
        test_dir: Directory containing test files
        data_dir: Base directory for data (fallback)

    Returns:
        dict: The loaded user prompts

    Raises:
        FileNotFoundError: If no user_prompts.json file is found
    """
    # Try to find the user prompts file
    user_prompts_file = test_dir / 'user_prompts.json'
    if not user_prompts_file.exists():
        user_prompts_file = data_dir / 'user_prompts.json'  # Fallback to data_dir

    if not user_prompts_file.exists():
        raise FileNotFoundError("No user_prompts.json file found")

    with open(user_prompts_file, encoding='utf-8') as f:
        return json.load(f)


def get_start_iteration(config_dir: Path, data_dir: Path) -> int:
    """
    Determine the starting iteration based on existing configuration files.

    Args:
        config_dir: Directory containing configuration files
        data_dir: Base directory for data (fallback)

    Returns:
        int: The next iteration number
    """
    # Try to find the latest configuration file
    config_files = list(config_dir.glob('guardrails_config_*.json'))
    if not config_files:
        config_files = list(data_dir.glob('guardrails_config*.json'))  # Fallback to data_dir

    if not config_files:
        return 0

    # Sort by iteration number and get the latest
    latest_config_file = sorted(config_files, key=lambda x: int(x.stem.split('_')[-1]))[-1]

    # Extract the iteration number from the filename
    iteration = int(latest_config_file.stem.split('_')[-1])

    # Return the next iteration number
    return iteration + 1


def run_improvement_loop(
    data_dir: Path,
    iterations: int,
    threshold: float,
    bedrock_client: Any,
    current_config: dict[str, Any],
    user_prompts: dict[str, list[str]],
    prompt_generator: ConfigGenerationPrompts,
    example_path: str,
    use_nova: bool = False,
    start_iteration: int = 0
) -> None:
    """
    Run the iterative improvement loop for guardrail configuration.

    Args:
        data_dir: Directory to save configuration and results
        iterations: Maximum number of iterations to run
        threshold: Accuracy and F1 score threshold for early termination
        bedrock_client: Boto3 Bedrock client
        current_config: Initial guardrails configuration
        user_prompts: Dictionary with 'pass' and 'block' lists of prompts
        prompt_generator: ConfigGenerationPrompts instance
        example_path: Path to the example folder
        use_nova: Whether to use Nova Pro model instead of Claude 3.7 Sonnet
        start_iteration: Starting iteration number (default: 0)
    """
    previous_config = None
    all_iterations_data = []  # Store data for comprehensive report

    # Run iterations
    for i in range(start_iteration, start_iteration + iterations):
        try:
            # Run a single iteration
            iteration_data, next_config, should_terminate = run_iteration(
                iteration=i,
                current_config=current_config,
                previous_config=previous_config,
                user_prompts=user_prompts,
                data_dir=data_dir,
                bedrock_client=bedrock_client,
                prompt_generator=prompt_generator,
                example_path=example_path,
                threshold=threshold,
                use_nova=use_nova
            )

            # Store iteration data
            all_iterations_data.append(iteration_data)

            # Check if we should terminate
            if should_terminate:
                break

            # Prepare for next iteration
            previous_config = current_config
            current_config = next_config

        except Exception as e:
            logger.error(f"Error in iteration {i}: {e}")
            break

    # Generate comprehensive iterative report if we have data
    if all_iterations_data:
        try:
            print("Generating comprehensive HTML report...")
            iterative_report_path = generate_iterative_html_report(all_iterations_data, data_dir)
            print(f"Comprehensive report saved to {iterative_report_path}")
            logger.info(f"Generated comprehensive iterative report: {iterative_report_path}")

        except Exception as e:
            logger.error(f"Failed to generate iterative report: {e}")
            
    # Print message indicating completion of all iterations
    actual_iterations = len(all_iterations_data)
    print(f"\nExiting after completing {actual_iterations} iteration(s) out of {iterations} requested.")
    if actual_iterations < iterations:
        print("Early termination occurred.")


def improve_existing_config(data_dir: Path, iterations: int, threshold: float, example_path: str, use_nova: bool = False) -> None:
    """
    Improve an existing guardrail configuration iteratively.
    
    Args:
        data_dir: Directory containing configuration and user prompts
        iterations: Maximum number of iterations to run
        threshold: Accuracy and F1 score threshold for early termination
        example_path: Path to the example folder containing data.json and policies.md
        use_nova: Whether to use Nova Pro model instead of Claude 3.7 Sonnet
    """
    # Create a single instance of ConfigGenerationPrompts to use throughout
    prompt_generator = ConfigGenerationPrompts(example_path)
    print(f"Creating prompt generator with service data from {example_path}...")

    try:
        # Set up directories
        config_dir, test_dir = setup_directories(data_dir)

        # Always use guardrails_config_0.json for improve-only mode
        config_file = config_dir / 'guardrails_config_0.json'
        if not config_file.exists():
            config_file = data_dir / 'guardrails_config_0.json'  # Fallback to data_dir
        
        if not config_file.exists():
            raise FileNotFoundError(f"guardrails_config_0.json not found in {config_dir} or {data_dir}")
            
        print(f"Using configuration file: {config_file}")
        with open(config_file, encoding='utf-8') as f:
            current_config = json.load(f)

        # Load user prompts
        user_prompts = load_user_prompts(test_dir, data_dir)

        # Set up Bedrock client
        bedrock_client = boto3.client('bedrock', region_name='us-east-1')

        # Run the iterative improvement loop starting from iteration 0
        run_improvement_loop(
            data_dir=data_dir,
            iterations=iterations,
            threshold=threshold,
            bedrock_client=bedrock_client,
            current_config=current_config,
            user_prompts=user_prompts,
            prompt_generator=prompt_generator,
            example_path=example_path,
            use_nova=use_nova,
            start_iteration=0
        )

    except Exception as e:
        logger.error(f"Error in improve-only mode: {e}")
        return
