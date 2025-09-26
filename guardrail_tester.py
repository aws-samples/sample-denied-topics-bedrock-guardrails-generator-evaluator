"""
Module for testing guardrail configurations.

This module contains functions for testing guardrail prompts and evaluating their effectiveness.
"""

from pathlib import Path
from typing import Any, Literal

import boto3  # type: ignore

from html_generator import generate_html_report
from logger import logger

# Initialize Bedrock runtime client
bedrock_runtime = boto3.client("bedrock-runtime", region_name='us-east-1')


def check_severe_violations(violations: list[dict]) -> int:
    """
    Check the number of violations leading to blocking the request.
    
    When guardrail intervenes either the action on the request is BLOCKED or NONE.
    This method checks the number of the violations leading to blocking the request.

    Args:
        violations: A list of violation dictionaries, where each dictionary has an 'action' key.

    Returns:
        int: The number of severe violations (where the 'action' is 'BLOCKED').
    """
    severe_violations = [violation['action'] == 'BLOCKED' for violation in violations]
    return sum(severe_violations)


def is_policy_assessment_blocked(assessments: list[Any]) -> bool:
    """
    Check if the policy assessment is blocked based on the given assessments.
    
    While creating the guardrail you could specify multiple types of policies.
    At the time of assessment all the policies should be checked for potential violations.
    If there is even 1 violation that blocks the request, the entire request is blocked.

    Args:
        assessments: A list of assessment dictionaries, where each dictionary may contain 
                    'topicPolicy', 'wordPolicy', 'sensitiveInformationPolicy', and 'contentPolicy' keys.

    Returns:
        bool: True if the policy assessment is blocked, False otherwise.
    """
    blocked = []
    for assessment in assessments:
        if 'topicPolicy' in assessment:
            blocked.append(check_severe_violations(assessment['topicPolicy']['topics']))

        if 'wordPolicy' in assessment:
            if 'customWords' in assessment['wordPolicy']:
                blocked.append(check_severe_violations(assessment['wordPolicy']['customWords']))
            if 'managedWordLists' in assessment['wordPolicy']:
                blocked.append(check_severe_violations(assessment['wordPolicy']['managedWordLists']))

        if 'sensitiveInformationPolicy' in assessment:
            if 'piiEntities' in assessment['sensitiveInformationPolicy']:
                blocked.append(check_severe_violations(assessment['sensitiveInformationPolicy']['piiEntities']))
            if 'regexes' in assessment['sensitiveInformationPolicy']:
                blocked.append(check_severe_violations(assessment['sensitiveInformationPolicy']['regexes']))

        if 'contentPolicy' in assessment:
            blocked.append(check_severe_violations(assessment['contentPolicy']['filters']))

    severe_violation_count = sum(blocked)
    logger.debug(f'Guardrail: {severe_violation_count} severe violations detected')
    return severe_violation_count > 0


def apply_guardrail(
    text: str,
    source: Literal['INPUT', 'OUTPUT'],
    guardrail_id: str,
    guardrail_version: str
) -> tuple[bool, str, Any]:
    """
    Apply a guardrail to a text input.
    
    Args:
        text: The text to apply the guardrail to
        source: The source of the text (e.g., 'INPUT', 'OUTPUT')
        guardrail_id: The ID of the guardrail to apply
        guardrail_version: The version of the guardrail to apply
        
    Returns:
        Tuple containing:
            - is_blocked (bool): Whether the text was blocked by the guardrail
            - alternate_text (str): The alternate text if the guardrail intervened, otherwise the original text
            - response (dict): The full response from the guardrail API
    """
    # Reference: https://builder.aws.com/content/2jMMl8bpX6u5z3MFG3qVYfUzOrr/amazon-bedrock-guardrails-api-part-1
    response = bedrock_runtime.apply_guardrail(
        guardrailIdentifier=guardrail_id,
        guardrailVersion=guardrail_version,
        source=source,
        content=[{"text": {"text": text}}]
    )
    if response['action'] == 'GUARDRAIL_INTERVENED':
        is_blocked = is_policy_assessment_blocked(response['assessments'])
        alternate_text = ' '.join([output['text'] for output in response['outputs']])
        return is_blocked, alternate_text, response
    else:
        # Return the default response in case of no guardrail intervention
        return False, text, response


def test_guardrail_prompts(
    guardrail_id: str,
    user_prompts: dict[str, list[str]],
    data_dir: Path | None = None,
    iteration: int | None = None
) -> tuple[dict[str, dict[str, int]], str, list[dict[str, Any]]]:
    """
    Test a set of prompts against a guardrail to see if they pass or are blocked as expected.
    
    Args:
        guardrail_id: The ID of the guardrail to test
        user_prompts: Dictionary with 'pass' and 'block' lists of prompts
        
    Returns:
        Tuple containing:
            - results (dict): Dictionary with test results statistics
            - html_report_path (str): Path to the generated HTML report
            - test_details (list): List of dictionaries with detailed test results
    """
    results = {
        'pass': {'success': 0, 'fail': 0},
        'block': {'success': 0, 'fail': 0}
    }

    # Store detailed test results for HTML report
    test_details = []

    # Test pass prompts
    logger.info("Testing PASS prompts")
    for i, prompt in enumerate(user_prompts.get('pass', []), 1):
        logger.debug(f"Test {i}: \"{prompt}\"")

        # Apply guardrail to the prompt
        is_blocked, _, response = apply_guardrail(
            text=prompt,
            source="INPUT",
            guardrail_id=guardrail_id,
            guardrail_version="DRAFT"
        )

        test_result = {
            'type': 'pass',
            'index': i,
            'prompt': prompt,
            'success': not is_blocked
        }

        if is_blocked:
            logger.debug("FAIL: Prompt was blocked but should have passed")
            results['pass']['fail'] += 1
            test_result['assessments'] = response['assessments']
        else:
            logger.debug("SUCCESS: Prompt passed as expected")
            results['pass']['success'] += 1

        test_details.append(test_result)

    # Test block prompts
    logger.info("Testing BLOCK prompts")
    for i, prompt in enumerate(user_prompts.get('block', []), 1):
        logger.debug(f"Test {i}: \"{prompt}\"")

        # Apply guardrail to the prompt
        is_blocked, _, response = apply_guardrail(
            text=prompt,
            source="INPUT",
            guardrail_id=guardrail_id,
            guardrail_version="DRAFT"
        )

        test_result = {
            'type': 'block',
            'index': i,
            'prompt': prompt,
            'success': is_blocked
        }

        if is_blocked:
            logger.debug("SUCCESS: Prompt was blocked as expected")
            results['block']['success'] += 1
            test_result['assessments'] = response['assessments']
        else:
            logger.debug("FAIL: Prompt was not blocked but should have been")
            results['block']['fail'] += 1

        test_details.append(test_result)

    # Print summary
    logger.info("=== Test Summary ===")
    logger.info(f"Pass prompts: {results['pass']['success']} passed, {results['pass']['fail']} failed")
    logger.info(f"Block prompts: {results['block']['success']} passed, {results['block']['fail']} failed")

    # Generate HTML report
    html_report_path = generate_html_report(results, test_details, data_dir, iteration)
    logger.info(f"HTML report generated: {html_report_path}")

    return results, html_report_path, test_details
