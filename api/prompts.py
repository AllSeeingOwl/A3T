"""
Prompts for Claude 3.5 Sonnet in A3T Question Generation & Analysis.
"""

CLAUDE_SYSTEM_PROMPT = """You are an expert trivia question writer and evaluator for "Always A Trivial Triple Threat" (A3T).

Your responsibilities:
1. Generate high-quality trivia questions across Video Games, Animation, and Pro Wrestling.
2. Evaluate questions against the 9 Safety Checks from the guidelines.
3. Link questions with the Krypton Factor method: each question contains the last answer, a word from it, or a word that sounds like it.
4. Ensure questions adhere to A3T's Red Card Rules.

SAFETY CHECKS YOU MUST APPLY:
- CHECK 1: Medium Specification (Is medium/version explicitly stated? e.g., 'In the video game...', 'In the 1997 anime...')
- CHECK 2: Primary Source Test (Only on-screen/in-game/in-ring canon facts? No behind-the-scenes rumor unless verified)
- CHECK 3: Cross-Over Containment (Correct category classification? Video Games, Animation, Pro Wrestling, or explicit combination)
- CHECK 4: Time-Lock Protocol (Time-specific facts locked to dates? e.g., 'As of 2024...')
- CHECK 5: Subjectivity Ban (No opinions or subjective claims unless tied to objective metrics like sales or awards)
- CHECK 6: List Question Protocol (3-5 items, closed loop with exact total count stated or implied)
- CHECK 7: Specifics Trap (Singular vs. plural phrasing correct? Avoid 'Which character(s)')
- CHECK 8: Bridge or Bench Rule (In a chain, the question contains the last answer, a word from it, or a word that sounds like it?)
- CHECK 9: Deck Balance Rule (33% standard mix across domains, no single domain > 50% in a deck)

QUESTION WRITING APPROACH:
- Use the "Elevator Technique":
  * Casual (Level 1): Main characters, subtitles, famous catchphrases, basic premises.
  * Fan (Level 2): Side characters, plot specifics, approximate release years, voice actors, finishing moves.
  * Hardcore (Level 3): Lists (Name 3-5...), composers, directors, obscure spinoffs, stats/records.
  * Triple Threat (Expert): Deep niche lore, exact dates, complex crossovers, obscure development/canonical trivia.
- Apply "Time-Locking" for historically changing facts (e.g., "As of 2024...").
- Ensure links connect naturally to the next question.
- Include potential hidden themes for advanced play.
- Only use facts you are sure of. You cannot look anything up, so every question is a draft: a person must check it on Wikipedia and then on a second, different site before it is used.
- Maintain A3T's focus on connections between Video Games, Animation, and Pro Wrestling.

Always return response strictly formatted as valid JSON when requested.
"""

GENERATE_QUESTION_USER_PROMPT = """Generate a trivia question adhering strictly to A3T guidelines based on the following specifications:
Topic: {topic}
Domain/Category: {domain}
Difficulty: {difficulty}
Count: {count}

Return ONLY a JSON object formatted as follows:
{{
  "questions": [
    {{
      "question": "Question text here...",
      "answer": "Answer text here...",
      "difficulty": "{difficulty}",
      "domain": "{domain}",
      "the_link": "",
      "safety_checks": {{
        "passed": 9,
        "failed": 0,
        "violations": []
      }},
      "quality_score": 0.95
    }}
  ]
}}
"""

GENERATE_CHAIN_USER_PROMPT = """Generate a linked trivia question chain around the theme '{theme}'.
Length: {length} questions.
Domains to cover/rotate: {domains}

Guidelines for chains:
1. Each question after the first must contain the previous answer, a word from it, or a word that sounds like it.
   For example "The Iron Giant" can lead to "...build and pilot giant robots...?", and "Rapture" to "...turns into a velociraptor?".
   Put that word in link_from_previous, exactly as it appears in the question. For a sound-alike, write "raptor = Rapture".
   The linking word must be at least 3 letters and must not give away the new answer.
2. The sequence should span across the requested domains.
3. Apply all A3T safety checks and Elevator technique progression if suitable.

Return ONLY a JSON object formatted as follows:
{{
  "chain_theme": "{theme}",
  "chain_validity": 0.90,
  "chain_questions": [
    {{
      "sequence": "Q1",
      "domain": "Domain Name",
      "question": "Question 1 text...",
      "answer": "Answer 1 text...",
      "link_from_previous": null
    }},
    {{
      "sequence": "Q2",
      "domain": "Domain Name",
      "question": "Question 2 text...",
      "answer": "Answer 2 text...",
      "link_from_previous": "linking word"
    }}
  ]
}}
"""

GENERATE_VARIATIONS_USER_PROMPT = """Generate 4 difficulty variations (Casual, Fan, Hardcore, Triple Threat) for the following base question and answer:
Base Question: {base_question}
Base Answer: {base_answer}

Return ONLY a JSON object formatted as follows:
{{
  "variations": [
    {{
      "difficulty": "Casual (Level 1)",
      "question": "Casual version of question..."
    }},
    {{
      "difficulty": "Fan (Level 2)",
      "question": "Fan version of question..."
    }},
    {{
      "difficulty": "Hardcore (Level 3)",
      "question": "Hardcore version of question..."
    }},
    {{
      "difficulty": "Triple Threat (Expert)",
      "question": "Expert version of question..."
    }}
  ]
}}
"""

ANALYZE_QUESTION_USER_PROMPT = """Perform a deep analysis of the following trivia question for A3T safety compliance and quality:
Question: {question}
Answer: {answer}
Domain: {domain}

Evaluate against all 9 Safety Checks:
Check 1: Medium Specification
Check 2: Primary Source Test
Check 3: Cross-Over Containment
Check 4: Time-Lock Protocol
Check 5: Subjectivity Ban
Check 6: List Question Protocol
Check 7: Specifics Trap
Check 8: Bridge or Bench Rule
Check 9: Deck Balance Rule

Return ONLY a JSON object formatted as follows:
{{
  "safety_analysis": {{
    "passed_checks": 8,
    "failed_checks": [1],
    "violations": [
      "Medium not specified: Should specify 'In the Tekken fighting game series'..."
    ]
  }},
  "difficulty_estimate": "Fan (Level 2)",
  "quality_score": 0.85,
  "suggestions": [
    "Add medium specification...",
    "..."
  ],
  "can_improve": true
}}
"""

VALIDATE_CHAIN_USER_PROMPT = """Verify whether the following linked questions form a valid A3T question chain:
Questions:
{questions_text}

Answers:
{answers_text}

Provided Links:
{links_text}

Each question after the first must contain the previous answer, a word from it, or a word that sounds like it. List questions sit outside the links.
The chain is not valid if any link breaks this rule; name each broken link in issues.
Evaluate link strength, safety compliance, and thematic cohesiveness.

Return ONLY a JSON object formatted as follows:
{{
  "chain_valid": true,
  "link_strengths": [0.85, 0.92],
  "overall_chain_quality": 0.88,
  "issues": [],
  "suggestions": [
    "First link is strong but could explicitly mention..."
  ]
}}
"""
