```json
{
    "name": "string",
    "description": "string",
    "blockedInputMessaging": "string",
    "blockedOutputsMessaging": "string",
    "contextualGroundingPolicyConfig": { 
        "filtersConfig": [ 
            { 
                "action": "string",
                "enabled": boolean,
                "threshold": number,
                "type": "string"
            }
        ]
   },
   "topicPolicyConfig": {
        "tierConfig": {
            "tierName": "string"
        },
        "topicsConfig": [ 
            {
                "name": "string",
                "definition": "string",
                "examples": [ "string" ],
                "inputAction": "string",
                "inputEnabled": boolean,
                "outputAction": "string",
                "outputEnabled": boolean,
                "type": "string"
            }
        ]
   },
}
```

Information about the API:
* For contextualGroundingPolicyConfig:
   * Valid values for type include: GROUNDING | RELEVANCE
   * Valid values for action include: BLOCK | NONE
   * Valid values for threshold include: [0, 0.99]
   * GROUNDING checks if the model response is factually accurate based on the source and is grounded in the source, and RELEVANCE checks if the model response is relevant to the user query.  All model responses with a grounding or relevance score of less than the threshold value will be detected as hallucinations and blocked.
* For topicPolicyConfig:
   * Valid values for type include: DENY
   * Valid values for action include: BLOCK | NONE
   * 'definition' and 'examples' should be less than or equal to 100 characters.
   * Create denied topics based on the service domain and example conversations.
* Additional information:
   * For actions, BLOCK blocks the content and replace it with blocked messaging, NONE takes no action but return detection information in the trace response.
   * Make sure the parameters follow exactly the API schema provided.  For example, 'filtersConfig' has a parameter called 'action', but 'topicsConfig' does not.
   * 'name' must satisfy regular expression pattern: [0-9a-zA-Z-_]+
   * 'description' should be less than or equal to 200 characters.
   * 'tierConfig.tierName' should always default to CLASSIC.
   