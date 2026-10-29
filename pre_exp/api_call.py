from dotenv import load_dotenv
from openai import OpenAI
load_dotenv(override=True)

def get_response(user_prompt,model = "gpt-6-astra", client = OpenAI()):
    new_response = client.responses.create(
        model=model,
        input=user_prompt,
        reasoning={"effort": "max"},
    )
    return new_response
C4 = """I research within Retail Store Image research. I have measured participants' self-image, the perceived personality of a store and willingness to recommend the store. For self-image and store personality I have measures on five dimensions (Store Personality Scale; d’Astous & Lévesque, 2003): Enthusiasm, Sophistication, Unpleasantness, Genuineness and Solidity. Each participant independently rated to what extent the dimensions apply to themselves and to what extent they apply to the store. For willingness to recommend I have a continuous measure of participants' agreement to the statement "I would recommend this store to my friends." Higher values correspond to higher agreement. I would like to test the following hypothesis: Congruence between self-image and store personality is positively associated with willingness to recommend. Please provide me with the appropriate statistical model to test my hypothesis, as well as the R code to estimate the model.
"""

response = get_response(C4)
# Token-Verbrauch auslesen
prompt_tokens = response.usage.input_tokens      # Input-Tokens
completion_tokens = response.usage.output_tokens  # Output-Tokens
total_tokens =   prompt_tokens + completion_tokens # Gesamt-Tokens

# Ergebnisse anzeigen
print(f"Input-Tokens (Prompt): {prompt_tokens}")
print(f"Output-Tokens (Completion): {completion_tokens}")
print(f"Gesamt-Tokens: {total_tokens}")
print(response.output_text)
print(response)