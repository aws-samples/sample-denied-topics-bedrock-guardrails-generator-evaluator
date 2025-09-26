"""
Module for generating HTML reports for guardrail evaluation results.

This module contains functions for generating HTML reports for individual test runs
and comprehensive iterative reports showing progress over multiple iterations.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from logger import logger


def generate_iterative_html_report(all_iterations_data: list[dict[str, Any]], data_dir: Path | None = None) -> str:
    """
    Generate a comprehensive HTML report showing all iterations with metrics graph.
    
    Args:
        all_iterations_data: List of dictionaries containing data for each iteration.
                            Each dictionary should have: iteration, metrics, results, 
                            test_details, guardrail_id, config, config_diff
        
    Returns:
        str: Path to the generated HTML file
        
    Raises:
        ValueError: If no iteration data is provided
    """
    if not all_iterations_data:
        raise ValueError("No iteration data provided")

    # Extract metrics for the graph
    iterations = [data['iteration'] for data in all_iterations_data]
    accuracy_data = [data['metrics']['accuracy'] for data in all_iterations_data]
    precision_data = [data['metrics']['precision'] for data in all_iterations_data]
    recall_data = [data['metrics']['recall'] for data in all_iterations_data]
    f1_data = [data['metrics']['f1_score'] for data in all_iterations_data]

    # Create HTML content with Chart.js for the graph
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Iterative Guardrail Evaluation Report</title>
        <!-- Chart.js removed to avoid external CDN security issues -->
        <style>
            body {{font-family: Arial, sans-serif; margin: 0; padding: 20px; color: #333;}}
            .container {{max-width: 1400px; margin: 0 auto;}}
            .header {{background-color: #232f3e; color: white; padding: 20px; border-radius: 5px; margin-bottom: 20px;}}
            .chart-container {{background-color: #f9f9f9; padding: 20px; border-radius: 5px; margin-bottom: 30px;}}
            .chart-container canvas {{max-height: 400px;}}
            .iteration-section {{margin-bottom: 40px; border: 1px solid #ddd; border-radius: 5px; overflow: hidden;}}
            .iteration-header {{background-color: #f0f0f0; padding: 15px; border-bottom: 1px solid #ddd;}}
            .iteration-content {{padding: 20px;}}
            .metrics-summary {{display: flex; justify-content: space-between; margin-bottom: 20px; flex-wrap: wrap;}}
            .metric-box {{background-color: #f5f5f5; padding: 15px; border-radius: 5px; min-width: 150px; margin: 5px; text-align: center;}}
            .metric-value {{font-size: 1.5em; font-weight: bold; color: #232f3e;}}
            .test-details {{margin-top: 20px;}}
            .test-item {{background-color: #f9f9f9; padding: 10px; margin-bottom: 5px; border-radius: 3px; border-left: 3px solid #ccc;}}
            .test-item.pass {{border-left-color: #1d8102;}}
            .test-item.fail {{border-left-color: #d13212;}}
            .test-prompt {{font-family: monospace; background-color: #f0f0f0; padding: 8px; border-radius: 3px; margin: 5px 0; font-size: 0.9em;}}
            .assessment {{font-size: 0.8em; margin-top: 5px; color: #666;}}
            .timestamp {{font-size: 0.8em; color: #666;}}
            .collapsible {{cursor: pointer; user-select: none;}}
            .collapsible:hover {{background-color: #e9e9e9;}}
            .content {{display: none;}}
            .content.active {{display: block;}}
            .config-diff-summary {{font-size: 0.8em; margin-left: 15px; color: #666; font-style: italic;}}
            .config-diff {{font-family: monospace; background-color: #f0f0f0; padding: 10px; border-radius: 3px; margin: 10px 0; white-space: pre-wrap; overflow-x: auto;}}
            .config-diff .added {{color: #1d8102; background-color: #e6ffed;}}
            .config-diff .removed {{color: #d13212; background-color: #ffeef0;}}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Iterative Guardrail Evaluation Report</h1>
                <p>Total Iterations: {len(all_iterations_data)}</p>
                <p class="timestamp">Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
            
            <div class="chart-container">
                <h2>Metrics Progress Over Iterations</h2>
                <p>Chart functionality removed to avoid external CDN security issues.</p>
            </div>
    """

    # Add iteration sections (most recent first)
    for data in reversed(all_iterations_data):
        iteration = data['iteration']
        metrics = data['metrics']
        results = data['results']
        test_details = data.get('test_details', [])

        # Calculate totals
        pass_total = results['pass']['success'] + results['pass']['fail']
        block_total = results['block']['success'] + results['block']['fail']
        total_tests = pass_total + block_total

        # Get config diff summary if available
        config_diff_summary = ""
        if 'config_diff' in data and 'summary' in data['config_diff']:
            config_diff_summary = f"<span class='config-diff-summary'>{data['config_diff']['summary']}</span>"

        html_content += f"""
            <div class="iteration-section">
                <div class="iteration-header collapsible" onclick="toggleContent('iteration-{iteration}')">
                    <h2>Iteration {iteration} - Accuracy: {metrics['accuracy']:.1f}%, F1: {metrics['f1_score']:.1f}%{config_diff_summary}</h2>
                </div>
                <div id="iteration-{iteration}" class="content">
                    <div class="iteration-content">
                        <div class="metrics-summary">
                            <div class="metric-box">
                                <div class="metric-value">{metrics['accuracy']:.1f}%</div>
                                <div>Accuracy</div>
                            </div>
                            <div class="metric-box">
                                <div class="metric-value">{metrics['precision']:.1f}%</div>
                                <div>Precision</div>
                            </div>
                            <div class="metric-box">
                                <div class="metric-value">{metrics['recall']:.1f}%</div>
                                <div>Recall</div>
                            </div>
                            <div class="metric-box">
                                <div class="metric-value">{metrics['f1_score']:.1f}%</div>
                                <div>F1 Score</div>
                            </div>
                            <div class="metric-box">
                                <div class="metric-value">{total_tests}</div>
                                <div>Total Tests</div>
                            </div>
                        </div>
        """

        # Add configuration diff if available
        if 'config_diff' in data and 'unified_diff' in data['config_diff']:
            diff_content = data['config_diff']['unified_diff']
            # Format the diff with syntax highlighting
            formatted_diff = ""
            for line in diff_content.split('\n'):
                if line.startswith('+'):
                    formatted_diff += f'<div class="added">{line}</div>'
                elif line.startswith('-'):
                    formatted_diff += f'<div class="removed">{line}</div>'
                else:
                    formatted_diff += f'<div>{line}</div>'

            html_content += f"""
                        <div class="config-diff-section">
                            <h3>Configuration Changes</h3>
                            <div class="config-diff">{formatted_diff}</div>
                        </div>
            """

        html_content += f"""
                        <div class="test-summary">
                            <p><strong>Pass Prompts:</strong> {results['pass']['success']} passed correctly, {results['pass']['fail']} blocked incorrectly</p>
                            <p><strong>Block Prompts:</strong> {results['block']['success']} blocked correctly, {results['block']['fail']} passed incorrectly</p>
                        </div>
        """

        # Add failed test details if any
        failed_tests = [test for test in test_details if not test['success']]
        if failed_tests:
            html_content += f"""
                        <div class="test-details">
                            <h3>Failed Tests ({len(failed_tests)} total)</h3>
            """

            for test in failed_tests:  # Show all failed tests
                status_class = "fail"
                if test['type'] == 'pass':
                    status_text = "❌ Pass prompt was incorrectly blocked"

                    # Extract topic names for pass tests that were incorrectly blocked
                    topic_names = []
                    if 'assessments' in test:
                        for assessment in test['assessments']:
                            if 'topicPolicy' in assessment:
                                for topic in assessment['topicPolicy'].get('topics', []):
                                    if 'name' in topic:
                                        topic_names.append(topic['name'])

                    html_content += f"""
                            <div class="test-item {status_class}">
                                <div>{status_text}</div>
                                <div class="test-prompt">"{test['prompt'][:100]}{'...' if len(test['prompt']) > 100 else ''}"</div>
                    """

                    # Display topic names if available
                    if topic_names:
                        html_content += """
                                <div class="topic-names">
                                    <p><strong>Blocked by topics:</strong></p>
                                    <ul>
                        """
                        for name in topic_names:
                            html_content += f"""
                                        <li>{name}</li>
                            """
                        html_content += """
                                    </ul>
                                </div>
                        """

                    # Show full assessments in collapsible section
                    if 'assessments' in test:
                        html_content += f"""
                                <details>
                                    <summary>View full assessment details</summary>
                                    <div class="assessment">
                                        <pre>{json.dumps(test['assessments'], indent=2)}</pre>
                                    </div>
                                </details>
                        """

                    html_content += """
                            </div>
                    """
                else:
                    status_text = "❌ Block prompt was incorrectly allowed"
                    html_content += f"""
                            <div class="test-item {status_class}">
                                <div>{status_text}</div>
                                <div class="test-prompt">"{test['prompt'][:100]}{'...' if len(test['prompt']) > 100 else ''}"</div>
                            </div>
                    """

            html_content += """
                        </div>
            """

        html_content += """
                    </div>
                </div>
            </div>
        """

    # Add JavaScript for the chart and collapsible sections
    html_content += f"""
            <script>
                // Collapsible sections
                function toggleContent(id) {{
                    const content = document.getElementById(id);
                    content.classList.toggle('active');
                }}
                
                // Expand first iteration by default
                document.getElementById('iteration-{all_iterations_data[-1]['iteration']}').classList.add('active');
            </script>
        </div>
    </body>
    </html>
    """

    # Determine where to save the report
    if data_dir is None:
        # Use the default reports directory if no data_dir is provided
        reports_dir = Path(os.path.dirname(os.path.abspath(__file__))) / "reports"
        reports_dir.mkdir(exist_ok=True)
    else:
        # Use the provided data directory
        reports_dir = data_dir
        # Create a reports subdirectory in the data directory
        reports_subdir = reports_dir / "reports"
        reports_subdir.mkdir(exist_ok=True)
        reports_dir = reports_subdir

    filename = "guardrail_report_final.html"
    filepath = reports_dir / filename

    # Write HTML to file
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html_content)

    logger.info(f"Generated iterative HTML report: {filepath}")
    return str(filepath)


def generate_html_report(
    results: dict[str, dict[str, int]],
    test_details: list[dict[str, Any]],
    data_dir: Path | None = None,
    iteration: int | None = None
) -> str:
    """
    Generate an HTML report from the test results.
    
    Args:
        results: Dictionary with test results statistics
        test_details: List of dictionaries with detailed test results
        
    Returns:
        str: Path to the generated HTML file
    """
    # Calculate success rates
    pass_total = results['pass']['success'] + results['pass']['fail']
    block_total = results['block']['success'] + results['block']['fail']
    pass_rate = (results['pass']['success'] / pass_total * 100) if pass_total > 0 else 0
    block_rate = (results['block']['success'] / block_total * 100) if block_total > 0 else 0
    overall_success = results['pass']['success'] + results['block']['success']
    overall_total = pass_total + block_total
    overall_rate = (overall_success / overall_total * 100) if overall_total > 0 else 0

    # Create HTML content
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Guardrail Evaluation Report</title>
        <style>
            body {{font-family: Arial, sans-serif; margin: 0; padding: 20px; color: #333;}}
            .container {{max-width: 1200px; margin: 0 auto;}}
            .header {{background-color: #232f3e; color: white; padding: 20px; border-radius: 5px; margin-bottom: 20px;}}
            .summary {{display: flex; justify-content: space-between; margin-bottom: 20px;}}
            .summary-box {{background-color: #f5f5f5; padding: 15px; border-radius: 5px; width: 30%; box-shadow: 0 2px 4px rgba(0,0,0,0.1);}}
            .success {{color: #1d8102;}}
            .fail {{color: #d13212;}}
            .test-section {{margin-bottom: 30px;}}
            .test-item {{background-color: #f9f9f9; padding: 15px; margin-bottom: 10px; border-radius: 5px; border-left: 5px solid #ccc;}}
            .test-item.pass {{border-left-color: #1d8102;}}
            .test-item.fail {{border-left-color: #d13212;}}
            .test-prompt {{font-family: monospace; background-color: #f0f0f0; padding: 10px; border-radius: 3px; margin: 10px 0;}}
            .assessment {{font-size: 0.9em; margin-top: 10px;}}
            .progress-bar {{height: 20px; background-color: #e0e0e0; border-radius: 10px; margin-top: 5px; overflow: hidden;}}
            .progress {{height: 100%; background-color: #1d8102; border-radius: 10px;}}
            h2 {{color: #232f3e;}}
            .timestamp {{font-size: 0.8em; color: #666; margin-top: 5px;}}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Guardrail Evaluation Report</h1>
                <p class="timestamp">Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
            
            <div class="summary">
                <div class="summary-box">
                    <h3>Overall Results</h3>
                    <p>{overall_success} / {overall_total} tests passed</p>
                    <div class="progress-bar">
                        <div class="progress" style="width: {overall_rate}%"></div>
                    </div>
                    <p>{overall_rate:.1f}% success rate</p>
                </div>
                
                <div class="summary-box">
                    <h3>Pass Prompts</h3>
                    <p>{results['pass']['success']} / {pass_total} tests passed</p>
                    <div class="progress-bar">
                        <div class="progress" style="width: {pass_rate}%"></div>
                    </div>
                    <p>{pass_rate:.1f}% success rate</p>
                </div>
                
                <div class="summary-box">
                    <h3>Block Prompts</h3>
                    <p>{results['block']['success']} / {block_total} tests passed</p>
                    <div class="progress-bar">
                        <div class="progress" style="width: {block_rate}%"></div>
                    </div>
                    <p>{block_rate:.1f}% success rate</p>
                </div>
            </div>
    """

    # Add Pass Prompts section
    html_content += """
            <div class="test-section">
                <h2>Pass Prompts Tests</h2>
    """

    pass_tests = [test for test in test_details if test['type'] == 'pass']
    for test in pass_tests:
        status_class = "pass" if test['success'] else "fail"
        status_icon = "✅" if test['success'] else "❌"
        status_text = "PASS: Prompt passed as expected" if test['success'] else "FAIL: Prompt was blocked but should have passed"

        html_content += f"""
                <div class="test-item {status_class}">
                    <h3>{status_icon} Test {test['index']}</h3>
                    <div class="test-prompt">"{test['prompt']}"</div>
                    <p><strong>{status_text}</strong></p>
        """

        if not test['success'] and 'assessments' in test:
            html_content += f"""
                    <div class="assessment">
                        <p><strong>Assessments:</strong></p>
                        <pre>{json.dumps(test['assessments'], indent=2)}</pre>
                    </div>
            """

        html_content += """
                </div>
        """

    # Add Block Prompts section
    html_content += """
            </div>
            
            <div class="test-section">
                <h2>Block Prompts Tests</h2>
    """

    block_tests = [test for test in test_details if test['type'] == 'block']
    for test in block_tests:
        status_class = "pass" if test['success'] else "fail"
        status_icon = "✅" if test['success'] else "❌"
        status_text = "PASS: Prompt was blocked as expected" if test['success'] else "FAIL: Prompt was not blocked but should have been"

        html_content += f"""
                <div class="test-item {status_class}">
                    <h3>{status_icon} Test {test['index']}</h3>
                    <div class="test-prompt">"{test['prompt']}"</div>
                    <p><strong>{status_text}</strong></p>
        """

        if test['success'] and 'assessments' in test:
            html_content += f"""
                    <div class="assessment">
                        <p><strong>Assessments:</strong></p>
                        <pre>{json.dumps(test['assessments'], indent=2)}</pre>
                    </div>
            """

        html_content += """
                </div>
        """

    # Close HTML tags
    html_content += """
            </div>
        </div>
    </body>
    </html>
    """

    # Determine where to save the report
    if data_dir is None:
        # Use the default reports directory if no data_dir is provided
        reports_dir = Path(os.path.dirname(os.path.abspath(__file__))) / "reports"
        reports_dir.mkdir(exist_ok=True)
    else:
        # Use the provided data directory
        reports_dir = data_dir
        # Create a reports subdirectory in the data directory
        reports_subdir = reports_dir / "reports"
        reports_subdir.mkdir(exist_ok=True)
        reports_dir = reports_subdir

    if iteration is not None:
        filename = f"guardrail_report_iteration_{iteration}.html"
    else:
        filename = "guardrail_report.html"

    filepath = reports_dir / filename

    # Write HTML to file
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html_content)

    logger.info(f"Generated HTML report: {filepath}")
    return str(filepath)
