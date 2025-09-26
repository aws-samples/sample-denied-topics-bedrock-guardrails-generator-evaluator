# Sample Automatic Guardrails Generator And Evaluator

## Overview
AI should streamline daily operations by automating repetitive tasks. A high-impact use case is automatically generating Amazon Bedrock guardrail configurations for restricted content. Because English is nuanced with countless patterns and structures, hand-crafting accurate “denied-topic” schemas that meet target performance metrics is difficult. This project lets organizations combine internal data and access policies with Bedrock models to automatically produce denied-topic guardrails and tune them to a desired accuracy and F1 score. Test data is also generated with the selected models; however, if you already have manually labeled data, you should use that as the ground truth.

## AI-Driven Guardrail Generation and Improvement Process
This tool uses an LLM (Claude or Nova Pro via `bedrock_client.py`) to generate or refine Amazon Bedrock Guardrails. It starts with `data.json` conversations and `policies.md` rules to create an initial config (`guardrails_config_0.json`) with denied topics, generating a labeled test dataset (`user_prompts.json`) with pass/block prompts. The config is tested (`guardrail_tester.py`) for accuracy and F1 score. Below a threshold (e.g., 95%), `improve_config_with_feedback` refines it using failed prompts and context, saving iterations as `guardrails_config_{i}.json` until the threshold is met. Improve-only mode refines existing configs, tracked by `html_generator.py` reports.

![Diagram of Guardrails Generation and Improvement Process](sample_guardrails_generator_evaluator_diagram.png)

## Project Structure

The project is organized into the following modules:

- `main.py`: Entry point for the application, handles command-line arguments and orchestrates the workflow
- `config_generator.py`: Handles generation and improvement of guardrail configurations
- `guardrail_tester.py`: Tests guardrail prompts against guardrail configurations
- `html_generator.py`: Generates HTML reports for test results
- `utils.py`: Utility functions for file operations, JSON parsing, and AWS operations
- `logger.py`: Provides a centralized logging system for the entire application
- `resources/`: Contains prompt templates and default configurations

## AWS Credentials Setup

To run this tool, you need to configure AWS credentials with permissions defined in `least_privilege_policy.json`. Follow the AWS documentation for setting up an IAM role or an AWS IAM Identity Center user and configuring the AWS CLI: [AWS CLI Configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-quickstart.html).

After configuring a profile (e.g., `my-bedrock-profile`) with `aws configure`, set the `AWS_PROFILE` environment variable:

```bash
export AWS_PROFILE=my-bedrock-profile
```

### Python Environment Setup (After PROFILE is Set)
Create and activate a local virtual environment, then install dependencies from `requirements.txt`:

1. Create the virtual environment:
   ```bash
   python3 -m venv .venv
   ```

2. Activate the virtual environment:
   ```bash
   source .venv/bin/activate  # On macOS/Linux
   # or
   .venv\Scripts\activate     # On Windows
   ```

3. Upgrade pip:
   ```bash
   python -m pip install --upgrade pip
   ```

4. Install dependencies (if `requirements.txt` exists):
   ```bash
   if [ -f requirements.txt ]; then
     pip install -r requirements.txt
   else
     echo "Note: requirements.txt not found — skipping pip install."
   fi
   ```

## Usage

### Basic Usage

```bash
python main.py --example-path /path/to/example/folder
```

The example folder should contain:
- `input/`: Subdirectory that contains:
  - `data.json`: Example conversations
  - `policies.md` (or similar): Policies for the guardrail

E.g., using the synthetic travel agent example we provide, you can run `python main.py --example-path ./travel`.

### Command-line Arguments

- `--example-path`: Path to the example folder (required)
- `--improve-only`: Skip initial generation and start from an existing configuration
- `--log-level`: Set the logging level (default: ERROR)
- `--iterations`: Number of improvement iterations to run (default: 10)
- `--threshold`: Accuracy and F1 score threshold (in %) for early termination (default: 95.0)
- `--model`: Model to use for generation and improvement (default: 'claude')
  - Available options:
    - `claude`: Uses Claude 3.7 Sonnet (model ID: anthropic.claude-3-7-sonnet-20250219-v1:0)
    - `nova`: Uses Amazon Nova Pro (model ID: amazon.nova-pro-v1:0)

### Improve-only Mode

To start from an existing configuration and improve it iteratively:

```bash
python main.py --example-path /path/to/example/folder --improve-only
```

This mode is useful when you already have a configuration and want to improve it. The tool will:
1. Find the configuration file in `{example-path}/config/guardrails_config_0.json`
2. Test it against the prompts in `{example-path}/test/user_prompts.json`
3. Generate improved configurations iteratively

**Note**: Even in improve-only mode, the `{example-path}/input/` directory with `data.json` and `policies.md` files is still required. These files are used during the improvement process to provide context for the LLM.

## Workflow

1. **Configuration Generation**: The tool uses an LLM to generate an initial guardrail configuration based on example conversations and policies.
2. **Testing**: The configuration is tested against a set of prompts to see if they pass or are blocked as expected.
3. **Improvement**: If the accuracy is below the threshold, the tool uses the LLM to improve the configuration based on test results.
4. **Reporting**: HTML reports are generated for each iteration, showing test results and metrics.
5. **Iteration**: Steps 2-4 are repeated until the accuracy threshold is reached or the maximum number of iterations is reached.

## Directory Structure

Each example is organized in the following structure:

```
example-path/            # Example path
  ├── input/             # Input files provided by the user (REQUIRED for both modes)
  │   ├── data.json      # Example conversations
  │   └── policies.md    # Policies for the guardrail
  ├── config/            # Generated configuration files
  │   ├── guardrails_config_0.json
  │   ├── guardrails_config_1.json
  │   └── ...
  ├── test/              # Test-related files
  │   └── user_prompts.json
  └── reports/           # Generated HTML reports
      ├── guardrail_report_iteration_0.html
      ├── guardrail_report_iteration_1.html
      ├── ...
      └── guardrail_iterative_report.html
```

### Input Files

To create a new example, you need to provide:

1. **data.json**: Example conversations between customers and support agents
2. **policies.md**: Policies for the guardrail

Place these files in an `input` directory within your example directory.

### Output Files

The tool generates the following outputs:

- **Configuration files** in the `config` directory
- **User prompts** in the `test` directory
- **HTML reports** in the `reports` directory

The tool provides detailed feedback at each step:

1. **Initial Configuration**:
   - Prints the reasoning behind the initial configuration
   - Saves the configuration to `config/guardrails_config_0.json`
   - Saves the test prompts to `test/user_prompts.json`

2. **Testing**:
   - For each iteration, prints the test results including accuracy, F1 score, and counts of correctly/incorrectly handled prompts
   - Generates an HTML report at `reports/guardrail_report_iteration_{i}.html`

3. **Improvement**:
   - Prints the reasoning behind each improved configuration
   - Shows a summary of changes made to the configuration
   - Saves the improved configuration to `config/guardrails_config_{i}.json`

4. **Final Report**:
   - Generates a comprehensive HTML report showing progress across all iterations
   - Saves the report to `reports/guardrail_iterative_report.html`

## Expected Results

The tool iteratively refines the guardrail configuration by analyzing test results and using an LLM to suggest improvements. This leads to steady increases in key metrics like Accuracy and F1 scores over iterations, continuing until the specified threshold (default: 95%) is reached or the maximum number of iterations is exhausted. Early iterations may show rapid gains as the configuration addresses obvious gaps, while later ones fine-tune for edge cases.

> ***Note***: This sample solution utilizes a GenAI model, which is inherently non-deterministic. Repeated runs will produce varying results. The key concept demonstrated is using GenAI for automated self-improvement, rather than the specific outputs shown in examples.

Here's an example chart from a sample run, illustrating the progression of Accuracy (cyan), Precision (pink), Recall (blue), and F1 Score (yellow) across 8 iterations:

![Metrics Progress Over Iterations](metrics_progress.png)

In this run, Accuracy climbed from ~85% to 99%, and F1 from ~80% to 97.6%, demonstrating effective convergence.

**Note**: In improve-only mode, the tool specifically looks for the latest guardrail configuration to be placed in the file named `guardrails_config_0.json` within the `config/` directory (or the example directory as a fallback). Ensure this file contains the most recent configuration you wish to improve from, as it serves as the baseline for all subsequent iterations, and the tool will error out if it is missing.

## Possible Improvements
The current implementation does not allow for the continuous incorporation of new input data, but you can enhance the code to support this feature. Since the input data remains static, the guardrails might become overly tailored (overfitted) to the existing dataset, potentially limiting their adaptability to new scenarios.

## HTML Reports and Chart.js Dependency

`chart.js`is currently modified to be a locally existing package (instructions below). This should be replaced later inside the `html_generator.py` to something like `<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>`

For now: The HTML reports include interactive charts that visualize metrics progress over iterations. These charts uses chart.js from jsdelivr CDN.