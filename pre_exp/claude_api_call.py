import anthropic
from dotenv import load_dotenv

load_dotenv(override=True)

client = anthropic.Anthropic()
CxPB = """I research within the Self-Congruity Theory.
I have measured participants self-image, brand-user image and willingness to pay more for the brand.
For self-image and brand-user image I have measures on 15 personality attributes, that reflect five major dimensions (Aaker's (1997) brand personality measure):  Down-to-earth (Sincerity), Honest (Sincerity), Wholesome (Sincerity), Cheerful (Sincerity), Daring (Excitement), Spirited (Excitement), Imaginative (Excitement), Up-to-date (Excitement), Reliable (Competence), Intelligent (Competence), Successful (Competence), Upper class (Sophistication), Charming (Sophistication), Outdoorsy (Ruggedness), Tough (Ruggedness). Each participant independently rated to what extent these attributes apply to them as well as to what extent the attributes apply to the typical user of the brand, using the brand personality measure by Aaker (1997).
For self-image participants rated to what extent these attributes apply to them. For brand-user image participants rated to what extent the attributes apply to the typical user of the brand.
For willingness to pay more for the brand I have a continuous measure for followers’ agreement to the following statement “I would pay a premium for this brand.” Higher values correspond to higher agreement.
I would like to test the following hypothesis: Self-image congruence has a positive effect on willingness to pay.
My idea is to calculate the absolute or squared difference between the self-image and the perceived image of a typical user of the brand for each attribute, and then to sum these up and use the sum as a predictor of participants' willingness to pay for the corresponding brand in a linear regression.
Please provide me with the appropriate statistical model to test my hypothesis, as well as the R code to estimate the model.
"""
with client.messages.stream(
    model="claude-opus-5-5",
    max_tokens=128000,
    output_config={"effort": "max"},
    messages=[{"role": "user", "content": CxPB}],
) as stream:
    response = stream.get_final_message()

# Bei Opus 5.5 kann die Antwort mehrere Blöcke enthalten (thinking + text)
text = "".join(b.text for b in response.content if b.type == "text")

print(text)
print("stop_reason:", response.stop_reason)
print("usage:", response.usage)