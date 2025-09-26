"""
Module for direct Bedrock API interactions.

This module provides functions for directly calling the Bedrock API without using amzn_eloise.
"""

import json
from typing import Any, Dict

import boto3  # type: ignore

from logger import logger

# Model ID mapping
MODEL_ID_MAPPING: Dict[str, str] = {
    "claude": "us.anthropic.claude-3-7-sonnet-20250219-v1:0",
    "nova": "us.amazon.nova-pro-v1:0"
}

# Initialize Bedrock runtime client
bedrock_runtime = boto3.client("bedrock-runtime", region_name='us-east-1')


def call_claude_model(
    system_prompt: str,
    user_message: str,
    model_id: str = "us.anthropic.claude-3-7-sonnet-20250219-v1:0",
    temperature: float = 0.0,
    top_p: float = 1.0,
    max_tokens: int = 10000
) -> dict[str, Any]:
    """
    Call Claude model directly using Bedrock API.

    Args:
        system_prompt: The system prompt to use
        user_message: The user message to send
        model_id: The Bedrock model ID to use
        temperature: The temperature parameter for generation
        top_p: The top_p parameter for generation
        max_tokens: The maximum number of tokens to generate

    Returns:
        dict: The parsed response from the model

    Raises:
        Exception: If the API call fails
    """
    try:
        # Prepare the request body according to Claude's API format
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "system": system_prompt,
            "messages": [
                {
                    "role": "user",
                    "content": user_message
                }
            ]
        }

        # Convert the request body to a JSON string
        request_body_str = json.dumps(request_body)

        # Call the Bedrock API
        logger.info(f"Calling Bedrock API with model {model_id}")
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=request_body_str
        )

        # Parse the response body
        body = response.get('body')
        if body is None:
            raise Exception("No response body received from Bedrock API")
        response_body = json.loads(body.read())

        # Extract the assistant's message
        assistant_message = response_body.get('content', [{}])[0].get('text', '')

        # Return a dictionary with the response details
        return {
            "message": {
                "text": assistant_message
            },
            "raw_response": response_body
        }

    except Exception as e:
        # Minimal medium-finding fix: lower severity but still re-raise (no behavior change)
        logger.warning("Error calling Bedrock API; propagating", exc_info=True)
        raise


def call_nova_model(
    system_prompt: str,
    user_message: str,
    model_id: str = "us.amazon.nova-pro-v1:0",
    temperature: float = 0.0,
    top_p: float = 1.0,
    top_k: int = 20,
    max_tokens: int = 10000
) -> dict[str, Any]:
    """
    Call Nova Pro model directly using Bedrock API.

    Args:
        system_prompt: The system prompt to use
        user_message: The user message to send
        model_id: The Bedrock model ID to use
        temperature: The temperature parameter for generation
        top_p: The top_p parameter for generation
        top_k: The top_k parameter for generation
        max_tokens: The maximum number of tokens to generate

    Returns:
        dict: The parsed response from the model

    Raises:
        Exception: If the API call fails
    """
    try:
        # Prepare the request body according to Nova Pro's API format
        request_body = {
            "schemaVersion": "messages-v1",
            "system": [
                {
                    "text": system_prompt
                }
            ],
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "text": user_message
                        }
                    ]
                }
            ],
            "inferenceConfig": {
                "maxTokens": max_tokens,
                "temperature": temperature,
                "topP": top_p,
                "topK": top_k
            }
        }

        # Convert the request body to a JSON string
        request_body_str = json.dumps(request_body)

        # Call the Bedrock API
        logger.info(f"Calling Bedrock API with model {model_id}")
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=request_body_str
        )

        # Get the raw response
        body = response.get('body')
        if body is None:
            raise Exception("No response body received from Bedrock API")
        raw_response = body.read()

        # Parse the response body
        response_body = json.loads(raw_response)

        # Extract the assistant's message
        content_blocks = response_body.get('output', {}).get('message', {}).get('content', [])
        assistant_message = ""
        for block in content_blocks:
            if 'text' in block:
                assistant_message += block.get('text', '')

        # The Nova model returns a JSON object inside a code block
        import re
        json_match = re.search(r'```json\s*({[\s\S]*?})\s*```', assistant_message)

        if json_match:
            # Extract the JSON object from the code block
            json_str = json_match.group(1)

            # Parse the JSON object
            try:
                extracted_json = json.loads(json_str)

                # Return the extracted JSON directly in the message
                assistant_message = json_str
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON from Nova response: {e}")

        # Return a dictionary with the response details
        return {
            "message": {
                "text": assistant_message
            },
            "raw_response": response_body
        }

    except Exception as e:
        # Minimal medium-finding fix: lower severity but still re-raise (no behavior change)
        logger.warning("Error calling Bedrock API; propagating", exc_info=True)
        raise
