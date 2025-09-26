"""
Utility functions for the RAAI Hackathon Auto Guardrails Evaluation tool.

This module contains utility functions for file operations, JSON parsing, and AWS operations.
"""

import json
import re
from pathlib import Path

import boto3  # type: ignore

from logger import logger


def read_markdown_file(md_filepath: str) -> str:
    """
    Read a markdown file and return its contents as a string.
    
    Args:
        md_filepath: Path to the markdown file
        
    Returns:
        str: The contents of the markdown file
        
    Raises:
        Exception: If the file cannot be read
    """
    file_path = Path(md_filepath)
    if not file_path.is_absolute():
        # Try to find the file relative to the current working directory first
        cwd_path = Path.cwd() / md_filepath
        if cwd_path.exists():
            file_path = cwd_path
        else:
            # If not found, try relative to the module directory
            module_path = Path(__file__).parent / md_filepath
            if module_path.exists():
                file_path = module_path
            else:
                # Try one level up from the module directory (project root)
                project_path = Path(__file__).parent.parent.parent / md_filepath
                if project_path.exists():
                    file_path = project_path

    if not file_path.exists():
        raise Exception(f"File not found: {file_path}")

    try:
        with open(file_path, encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        raise Exception(f"Failed to read markdown file {file_path}: {e}")


def read_json_file(json_filepath: str) -> dict:
    """
    Read a JSON file and return its parsed contents.
    
    Args:
        json_filepath: Path to the JSON file
        
    Returns:
        dict: The parsed JSON data
        
    Raises:
        Exception: If the file cannot be read or parsed
    """
    file_path = Path(json_filepath)
    if not file_path.is_absolute():
        # Try to find the file relative to the current working directory first
        cwd_path = Path.cwd() / json_filepath
        if cwd_path.exists():
            file_path = cwd_path
        else:
            # If not found, try relative to the module directory
            module_path = Path(__file__).parent / json_filepath
            if module_path.exists():
                file_path = module_path
            else:
                # Try one level up from the module directory (project root)
                project_path = Path(__file__).parent.parent.parent / json_filepath
                if project_path.exists():
                    file_path = project_path

    if not file_path.exists():
        raise Exception(f"File not found: {file_path}")

    try:
        with open(file_path, encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise Exception(f"Invalid JSON in file {file_path}: {e}")
    except Exception as e:
        raise Exception(f"Failed to read JSON file {file_path}: {e}")


def extract_json_from_llm_response(text: str) -> dict:
    """
    Extract JSON from LLM response text.
    
    Args:
        text: The LLM response text
        
    Returns:
        dict: The parsed JSON object
        
    Raises:
        ValueError: If no valid JSON is found in the response
    """
    # Clean the text to remove all control characters first
    clean_text = ''.join(ch for ch in text if ch >= ' ' or ch in '\t\n\r')

    # Try to find JSON in code blocks first
    json_pattern = r'```(?:json)?\s*({[\s\S]*?})\s*```'
    json_match = re.search(json_pattern, clean_text)

    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in code block: {e}")

    # If the entire text looks like JSON (starts with { and ends with })
    if clean_text.strip().startswith('{') and clean_text.strip().endswith('}'):
        try:
            return json.loads(clean_text)
        except json.JSONDecodeError as e:
            # Try a more aggressive approach - find the outermost JSON object
            try:
                # Find the first { and last }
                start = clean_text.find('{')
                end = clean_text.rfind('}') + 1
                if start >= 0 and end > start:
                    return json.loads(clean_text[start:end])
            except json.JSONDecodeError:
                raise ValueError(f"Invalid JSON format: {e}")

    raise ValueError("No valid JSON structure found in the response")


def delete_all_guardrails() -> None:
    """
    Delete all guardrails associated with the current AWS account.
    
    This function is useful for cleaning up before creating new guardrails,
    as AWS Bedrock has limits on the number of guardrails per account.
    """
    try:
        bedrock_client = boto3.client('bedrock', region_name='us-east-1')

        # Get all the guardrails
        response = bedrock_client.list_guardrails()
        guardrails = response.get('guardrails', [])
        logger.info(f"{len(guardrails)} guardrails available")

        # Delete each one
        for guardrail in guardrails:
            guardrail_id = guardrail['id']
            bedrock_client.delete_guardrail(guardrailIdentifier=guardrail_id)
            logger.info(f"Deleted guardrail id {guardrail_id}")

        logger.info("All guardrails deleted successfully")

    except Exception as e:
        logger.warning(f"Error deleting guardrails: {e}")
        raise
