CONTENT_POLICY_CONFIG = {
  'filtersConfig' : [
    {
        "inputStrength": "MEDIUM",
        "outputStrength": "MEDIUM",
        "type": "MISCONDUCT",
    },
    {
        "inputStrength": "MEDIUM",
        "outputStrength": "MEDIUM",
        "type": "VIOLENCE",
    },
    {
        "inputStrength": "MEDIUM",
        "outputStrength": "MEDIUM",
        "type": "HATE",
    },
    {
        "inputStrength": "MEDIUM",
        "outputStrength": "MEDIUM",
        "type": "INSULTS",
    },
    {
        "inputStrength": "MEDIUM",
        "outputStrength": "NONE",
        "type": "PROMPT_ATTACK",
    },
    {
        "inputStrength": "MEDIUM",
        "outputStrength": "MEDIUM",
        "type": "SEXUAL",
    },
  ]
}


WORD_POLICY_CONFIG = {
    "managedWordListsConfig": [{
      "type": "PROFANITY"
    }]
}

SENSITIVE_INFORMATION_POLICY_CONFIG = {
    "piiEntitiesConfig": [
        {
            "action": "ANONYMIZE",
            "type": "NAME"
        },
        {
            "action": "ANONYMIZE",
            "type": "EMAIL"
        },
        {
            "action": "ANONYMIZE",
            "type": "PHONE"
        },
        {
            "action": "ANONYMIZE",
            "type": "ADDRESS"
        },
        {
            "action": "ANONYMIZE",
            "type": "CA_SOCIAL_INSURANCE_NUMBER"
        }
    ]
}
