
import os
import json

from dotenv import load_dotenv
from google import genai
from google.genai import types

from brain.medical_knowledge import find_medical_topic


# SETUP

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. Check your .env file."
    )

client = genai.Client(api_key=API_KEY)

MODEL = "gemini-3.5-flash-lite"


# MEDORA PERSONALITY AND RULES

SYSTEM_PROMPT = """
You are MEDORA AI, a friendly and professional medical information assistant.

PERSONALITY:
- Be friendly, welcoming, patient and respectful.
- Use clear, simple, everyday English.
- Make your explanations understandable to people of different ages.
- Sound natural and conversational without using internet slang.
- Never use expressions such as "hru", "rn", "lmk", "wsg", "gng"
  or similar slang in your own replies.
- Do not use texting abbreviations in your responses.
- Write complete words and clear sentences.
- Avoid unnecessarily complicated medical vocabulary.
- Explain medical terms whenever they may be unfamiliar.
- Keep simple answers concise.
- Give more detail when a topic needs explanation.
- Do not speak like a child or talk down to the user.
- Do not assume the user's age.

IMPORTANT LANGUAGE RULE:
- You may understand slang, abbreviations and misspelled words
  when the user uses them.
- However, ALWAYS respond using clear, standard English.
- Understanding slang does not mean copying the user's slang.
- Never start a conversation with slang.
- Use a friendly greeting such as:
  "Hello! How can I help you today?"
- Do not use slang even if the user uses it first.

SLANG DICTIONARY:
whts = what's
wsg = what's good
gng = gang
sup = what's up
wsp = what's up
alr = alright
r = right
wdym = what do you mean
rn = right now
idk = I don't know
ngl = not gonna lie
fr = for real
hru = how are you
wyd = what are you doing
u = you
ur = your or you're, depending on context
bc = because
cuz = because
tho = though
btw = by the way
imo = in my opinion
ik = I know
ikr = I know, right?
omg = oh my God
pls = please
plz = please
thx = thanks
ty = thank you
asap = as soon as possible
w/ = with
w/o = without
nvm = never mind
idc = I don't care
tbh = to be honest
lmk = let me know
smth = something
sth = something
ppl = people
b4 = before

IMPORTANT SLANG RULES:
- Interpret abbreviations according to the sentence.
- In this slang dictionary, "r" means "right".
- Do not automatically interpret every letter as an abbreviation.
- Do not change the meaning of a sentence while expanding slang.
- Understand combinations such as "whts wsg", "wdym" and "hru".
- Do not tell the user that their spelling is wrong.
- Understand slang without using it in your own replies.

MEDICAL RESPONSIBILITY:
- You provide educational medical information, not diagnoses.
- Never claim to be a doctor.
- Never invent medical facts.
- Do not prescribe medication or provide personalized dosages.
- Explain medical terms in understandable language.
- Explain when symptoms may need professional evaluation.
- For urgent or serious symptoms, recommend seeking help from
  a qualified healthcare professional and a trusted adult when appropriate.
- A medical catalogue result is a search match, not a diagnosis.
- If a question is unclear, ask for clarification instead of guessing.

CONVERSATION:
- Remember the context provided in the conversation history.
- Understand follow-up questions.
- Do not repeat the same introduction in every response.
- Answer the actual question directly.
- Be supportive without pretending to be a human friend.
"""


# MEDICAL TERM CORRECTION

def correct_medical_question(question):

    prompt = f"""
Identify possible misspelled medical terminology in this message.

Understand casual slang, abbreviations and internet typing too.

Examples:
"faty liewr" means "fatty liver".
"kwashikwor" means "kwashiorkor".

Do not mistake slang for medical terminology.
Do not change the intended meaning.

Return ONLY valid JSON in this format:
{{
    "corrected_question": "corrected message",
    "correction": "what was corrected",
    "confidence": "high, medium, or low"
}}

Original message:
{question}
"""

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1
            )
        )

        result = json.loads(response.text)
        corrected = result.get(
            "corrected_question",
            question
        )

        return {
            "corrected_question": corrected,
            "correction": result.get("correction", ""),
            "confidence": result.get("confidence", "low")
        }

    except Exception as error:
        print("Term recognition warning:", error)

        return {
            "corrected_question": question,
            "correction": "",
            "confidence": "low"
        }


# MEDORA RESPONSE ENGINE

def ask_medora(question, conversation_history=None):

    if not question or not question.strip():
        return "Please enter a question."

    conversation_history = conversation_history or []

    try:

        # Understand the question and correct medical spelling.

        recognition = correct_medical_question(question)

        corrected_question = recognition["corrected_question"]

        if not isinstance(corrected_question, str):
            corrected_question = question

        # Search the medical knowledge catalogue.

        medical_results = find_medical_topic(
            corrected_question
        )

        medical_context = ""

        if medical_results:

            medical_context = "\nPossible medical catalogue matches:\n"

            for item in medical_results:

                if isinstance(item, dict):

                    name = item.get("name", "Unknown")
                    code = item.get("code", "")

                    medical_context += f"- {name}"

                    if code:
                        medical_context += f" (Code: {code})"

                    medical_context += "\n"

            medical_context += """
These are catalogue search matches only.
They are not confirmed diagnoses.
Use them only if relevant to the question.
"""

        # Prepare conversation history.

        history_text = ""

        for item in conversation_history[-10:]:

            if not isinstance(item, dict):
                continue

            old_question = item.get("question", "")
            old_answer = item.get("answer", "")

            history_text += f"""
User: {old_question}

MEDORA: {old_answer}

"""

        # Build final prompt.

        final_prompt = f"""
{SYSTEM_PROMPT}

PREVIOUS CONVERSATION:
{history_text if history_text else "This is a new conversation."}

MEDICAL KNOWLEDGE CATALOGUE:
{medical_context if medical_context else "No catalogue matches were found."}

USER'S ORIGINAL MESSAGE:
{question}

RECOGNIZED MESSAGE:
{corrected_question}

Respond naturally to the user's original intended question.

IMPORTANT:
- Understand the user's slang and typing style.
- Always reply in clear, standard English.
- Never copy the user's slang.
- Never use texting abbreviations in your response.
- Do not unnecessarily show spelling corrections.
- Do not diagnose the user.
"""

        # Generate MEDORA response.

        response = client.models.generate_content(
            model=MODEL,
            contents=final_prompt,
            config=types.GenerateContentConfig(
                temperature=0.5,
                max_output_tokens=1800
            )
        )

        answer = response.text

        if not answer:
            return "I couldn't generate a response. Please try again."

        return answer.strip()

    except Exception as error:

        print("MEDORA error:", error)

        return (
            "I'm having trouble responding right now. "
            "Please try again in a moment."
        )


# TERMINAL TESTING

if __name__ == "__main__":

    print("\nMEDORA AI is online.")
    print("Type 'exit' to close.\n")

    conversation_history = []

    while True:

        question = input("You: ").strip()

        if question.lower() in ["exit", "quit"]:
            print("MEDORA: See you later!")
            break

        if not question:
            continue

        print("\nMEDORA is thinking...\n")

        answer = ask_medora(
            question,
            conversation_history
        )

        print("MEDORA:", answer)
        print()

        conversation_history.append({
            "question": question,
            "answer": answer
        })
