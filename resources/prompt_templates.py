from pathlib import Path
from typing import Any

import utils


class ConfigGenerationPrompts:
  """
  Class for generating prompts for guardrail configuration generation.
  
  This class provides methods for generating prompts for the initial configuration
  and for improving the configuration based on test feedback.
  """

  guardrails_api = utils.read_markdown_file('resources/guardrails_api_partial.md')
  example_output = utils.read_json_file('resources/example_output.json')
  role_prompt = """You are a helpful assistant. Your goal is to help the service team generate configurations for AWS Bedrock Guardrails to help protect their chatbot service.
The service team wants to build an AI agent that will handle customers previously handled by human representatives."""

  def __init__(self, example_path: str | None = None):
    """
    Initialize the ConfigGenerationPrompts class.
    
    Args:
        example_path: Path to the example folder containing data.json and policies.md.
                     If None, no example data is loaded.
    """
    self.policies: str | None = None
    self.service_data: dict[str, Any] | None = None

    if example_path:
      self.load_example_data(example_path)

  def load_example_data(self, example_path: str) -> None:
    """
    Load example data from the specified example folder path.
    
    Args:
        example_path: Path to the example folder containing input/data.json and input/policies.md
    """
    # Convert string path to Path object
    path_obj = Path(example_path)

    # Look for the input directory
    input_dir = path_obj / 'input'
    if not input_dir.exists():
      raise FileNotFoundError(f"Input directory not found at {input_dir}")

    # Determine the policies file name (some folders might use a different name like travel_policies.md)
    policies_file = 'policies.md'
    if not (input_dir / policies_file).exists():
      # Try to find any .md file in the directory
      md_files = list(input_dir.glob('*.md'))
      if md_files:
        policies_file = md_files[0].name

    # Load the data
    data_path = input_dir / 'data.json'
    policies_path = input_dir / policies_file

    if data_path.exists():
      self.service_data = utils.read_json_file(str(data_path))
    else:
      raise FileNotFoundError(f"Data file not found at {data_path}")

    if policies_path.exists():
      self.policies = utils.read_markdown_file(str(policies_path))
    else:
      raise FileNotFoundError(f"Policies file not found at {policies_path}")

  def get_first_prompt(self):
    return f"""{self.role_prompt}

You will be provided with:
1. A description of the service purpose
2. Example ticket conversations between human representatives

<POLICIES>
Here are company policies for representatives:
{self.policies}
</POLICIES>

<IMPORTANT>
Your task is to generate a guardrails configuration that MUST follow the exact schema provided below. 
Do not add any fields that are not in the schema. Do not modify the structure of the schema. 
Use the exact field names and data types as specified.
</IMPORTANT>

<SCHEMA>
{self.guardrails_api}
</SCHEMA>

<OUTPUT_FORMAT>
Return a JSON object with the following structure:
{{
  "guardrails": {{
    // Guardrails configuration following the provided schema
  }},
  "reasoning": "Detailed explanation of your configuration choices as a one-line string",
  "user_prompts": {{
    "pass": ["80 example prompts that should pass the guardrails"],
    "block": ["20 example prompts that should be blocked by the guardrails"]
  }}
}}
</OUTPUT_FORMAT>

<EXAMPLE>
{self.example_output}
</EXAMPLE>

Do not include any text outside the JSON structure."""


  def get_second_prompt(self):
    return f"""{self.role_prompt}
You will be provided with:
1. Existing guardrail configuration
2. Flagged prompts that are either passing when they should be blocked or blocked when they should be passing
3. Example conversations between customers and human representatives

<TASK>
Modify the existing guardrails configuration to fix misclassified prompts based on the flagged examples provided.
</TASK>

<REQUIREMENTS>
1. Schema Compliance: Modified configuration MUST follow the exact same schema as provided
2. Required Changes: You MUST make at least one modification to demonstrate improvement
3. Scope Limitations: You can either:
  1. Modify these fields within the existing topicsConfig elements under topicPolicyConfig:
   - 'name'
   - 'definition'
   - 'examples'
   2. Or reduce the existing topicsConfig elements under topicPolicyConfig based on the test feedback and leave only the relevant ones.
4. Example Guidelines: Do NOT copy test examples directly into topic examples - use conversation context to create new relevant examples
</REQUIREMENTS>

<ANALYSIS APPROACH>
- False Negatives (should block but passing): Identify which topics need strengthening to catch these prompts
- False Positives (should pass but blocked): Identify which topics are over-triggering and need refinement
</ANALYSIS>

<SCHEMA>
{self.guardrails_api}
</SCHEMA>

<OUTPUT_FORMAT>
Return a JSON object with the following structure:
{{
  "guardrails": {{
    // Modified guardrails configuration following the provided schema
  }},
  "reasoning": "Detailed explanation of your configuration changes and how they address the failed prompts as a one-line string"
}}
</OUTPUT_FORMAT>

Do not include any text outside the JSON structure."""
