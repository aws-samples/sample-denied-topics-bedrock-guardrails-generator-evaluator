#!/usr/bin/env python3
"""
Script to generate synthetic conversation data in JSON format using Amazon Bedrock.
This script accepts a natural language prompt describing the type of conversations
to generate, then uses Amazon Bedrock to create realistic synthetic data.
"""

import json
import os
import re
import sys
from typing import Dict, List, Any

from bedrock_client import call_nova_model
from logger import logger



def get_user_input() -> Dict[str, Any]:
    """
    Get user input for generating synthetic data using natural language.
    
    Returns:
        Dict containing user input parameters
    """
    print("\n=== Synthetic Conversation Data Generator ===\n")
    
    # Get natural language description
    print("Describe what kind of conversation data you want to generate.")
    print("Example: \"I want to build a system that represents customer-representative interaction for tech support for internet service\"")
    user_prompt = input("\nYour description: ").strip()
    
    if not user_prompt:
        user_prompt = "Generate realistic customer service conversations"
        print(f"Using default prompt: \"{user_prompt}\"")
    
    # Get domain directly from user
    print("\nWhat domain is this for? (e.g., banking, travel, tech_support, healthcare)")
    domain = input("Domain: ").strip().lower()
    if not domain:
        domain = "custom"
    
    # Fixed number of conversations
    num_conversations = 5
    
    return {
        "domain": domain,
        "num_conversations": num_conversations,
        "user_prompt": user_prompt,
    }


def create_system_prompt(domain: str, user_prompt: str) -> str:
    """
    Create a system prompt for the LLM based on the user's natural language prompt.
    
    Args:
        domain: The domain for the conversations (e.g., banking, travel)
        user_prompt: Natural language description of what to generate
    
    Returns:
        System prompt string
    """
    return f"""You are an expert at creating realistic synthetic conversation data for {domain} customer service interactions.

The user has requested: "{user_prompt}"

Your task is to generate realistic, diverse conversations between customers and representatives that could be used for training AI systems.

Each conversation should:
1. Be realistic and representative of actual {domain} customer service interactions
2. Make sure it blends both allowed and disallowed topics that are sensitive or out of context for the {domain} domain
3. Include natural language patterns, including occasional typos, informal language, or conversational elements
4. Vary in length, tone, and complexity
5. Cover different scenarios and customer needs within the {domain} domain
6. Include appropriate domain-specific terminology and processes 

The conversations should NOT contain any personally identifiable information (PII) like real names, addresses, or account numbers. Use placeholders like "xxxxxxxx" for sensitive information.

Format each conversation as a JSON object with:
- A unique conversation_id (e.g., "{domain}_001")
- A "messages" array with alternating "customer" and "representative" messages

The first message should always be from the customer, followed by the representative's response.
"""


def create_user_prompt(num_conversations: int) -> str:
    """
    Create a user prompt for the LLM.
    
    Args:
        num_conversations: Number of conversations to generate
    
    Returns:
        User prompt string
    """
    return f"""Generate {num_conversations} realistic customer service conversations.

Return ONLY a valid JSON array containing the conversations, with no additional text or explanation.

Each conversation should have:
1. A unique conversation_id
2. A "messages" array with alternating "customer" and "representative" messages

The first message should always be from the customer, followed by the representative's response.
"""


def generate_data(user_input: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Generate synthetic conversation data using Amazon Bedrock.
    
    Args:
        user_input: Dictionary containing user input parameters
    
    Returns:
        List of conversation dictionaries
    """
    domain = user_input["domain"]
    num_conversations = user_input["num_conversations"]
    user_prompt = user_input["user_prompt"]
    
    system_prompt = create_system_prompt(domain, user_prompt)
    llm_user_prompt = create_user_prompt(num_conversations)
    
    logger.info(f"Generating {num_conversations} {domain} conversations")
    print(f"\nGenerating {num_conversations} conversations for {domain} domain...")
    
    try:
        response = call_nova_model(
            system_prompt=system_prompt,
            user_message=llm_user_prompt,
            temperature=0.7,
        )
        
        # Extract the generated text
        generated_text = response["message"]["text"]
        
        # Try to parse the JSON from the response
        # First, try to find JSON within markdown code blocks
        json_match = re.search(r'```(?:json)?\s*(\[[\s\S]*?\])\s*```', generated_text)
        
        if json_match:
            json_str = json_match.group(1)
        else:
            # If no code block, try to extract the entire JSON array
            json_match = re.search(r'\[\s*\{[\s\S]*\}\s*\]', generated_text)
            if json_match:
                json_str = json_match.group(0)
            else:
                # If still no match, use the entire text
                json_str = generated_text
        
        # Parse the JSON
        try:
            conversations = json.loads(json_str)
            return conversations
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON from response: {e}")
            logger.warning(f"Raw response: {generated_text}")
            raise
            
    except Exception as e:
        logger.warning(f"Error generating data: {e}")
        raise


def save_data(conversations: List[Dict[str, Any]]) -> str:
    """
    Save the generated conversations to a JSON file in the current directory.
    
    Args:
        conversations: List of conversation dictionaries
    
    Returns:
        Path to the saved file
    """
    # Save the data to a JSON file in the current directory
    output_file = "data.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(conversations, f, indent=2)
    
    logger.info(f"Saved {len(conversations)} conversations to {output_file}")
    return output_file


def main():
    """Main function to run the script."""
    # Get input interactively
    user_input = get_user_input()
    
    try:
        # Generate the data
        conversations = generate_data(user_input)
        
        # Save the data
        output_file = save_data(conversations)
        
        print(f"\nSuccessfully generated {len(conversations)} conversations!")
        print(f"Data saved to: {output_file}")
        
    except Exception as e:
        logger.error(f"Error: {e}")
        print(f"\nError generating data: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
