import base64

import streamlit as st
from groq import Groq

# Healthy Bites Smart Plate
# Free: photo scan (basic estimate) + manual calculator
# Premium (access code from Gumroad): full breakdown, swaps, recipe ideas
# Estimates only - not medical advice.

VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"
TEXT_MODEL = "openai/gpt-oss-120b"

STORE_LINK = "https://echoesofgratitude.gumroad.com"
WW_BUNDLE_LINK = "https://echoesofgratitude.gumroad.com/l/weight-watchers-recipes-bundle-2026"
KITCHEN_LINK = "https://echoesofgratitude.gumroad.com/l/diabetic-friendly-kitchen"

DISCLAIMER = (
    "Estimates only, based on your photo. This is not medical advice "
    "and does not replace guidance from your doctor or dietitian."
)

st.set_page_config(page_title="Healthy Bites Smart Plate", page_icon="🥗")

st.markdown(
    """
    <style>
    .stApp { background-color: #F7F3EA; }
    h1, h2, h3 { color: #1E4D2B !important; }
    .stButton > button {
        background-color: #2E7D46; color: white; border-radius: 24px;
        border: none; padding: 0.5rem 1.6rem; font-weight: 600;
    }
    .stButton > button:hover { background-color: #256B3B; color: white; }
    </style>
    """,
    unsafe_allow_html=True,
)


def client():
    return Groq(api_key=st.secrets["GROQ_API_KEY"])


def scan_photo(image_bytes, premium):
    b64 = base64.b64encode(image_bytes).decode()
    if premium:
        ask = (
            "You are a friendly nutrition assistant. Look at this meal photo and reply "
            "in simple English with these exact sections:\n"
            "ON YOUR PLATE: list each food you can see with a rough portion.\n"
            "ESTIMATED NUTRITION: total calories as a range, then protein, carbs, "
            "fat and fibre in grams (estimates).\n"
            "PLATE SCORE: a score out of 10 for balance, with one sentence why.\n"
            "POINTS-STYLE ESTIMATE: a simple points-style number for the meal "
            "(lower is lighter), labelled as an estimate only.\n"
            "HEALTHIER SWAPS: 3 easy swaps that keep the meal tasty.\n"
            "RECIPE IDEAS: 3 healthy recipe ideas using similar ingredients, "
            "one line each.\n"
            "Keep it warm and encouraging. Never give medical advice or promise "
            "weight loss. If the photo is not food, say so kindly."
        )
    else:
        ask = (
            "You are a friendly nutrition assistant. Look at this meal photo and reply "
            "in simple English with these exact sections:\n"
            "ON YOUR PLATE: list each food you can see.\n"
            "ESTIMATED CALORIES: a calorie range for the whole plate (estimate).\n"
            "PLATE SCORE: a score out of 10 for balance, with one sentence why.\n"
            "ONE TIP: one simple tip to make this plate healthier.\n"
            "Keep it short, warm and encouraging. Never give medical advice or "
            "promise weight loss. If the photo is not food, say so kindly."
        )
    response = client().chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": ask},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/jpeg;base64," + b64},
                    },
                ],
            }
        ],
    )
    return response.choices[0].message.content


def calculate(food, portion, premium):
    if premium:
        ask = (
            "You are a friendly nutrition assistant. Estimate the nutrition for "
            f"{portion} of {food}. Reply in simple English with sections: "
            "ESTIMATED NUTRITION (calories as a range, protein, carbs, fat, fibre "
            "in grams), POINTS-STYLE ESTIMATE (a simple points-style number, "
            "labelled estimate only), HEALTHIER SWAP (one easy swap), "
            "PAIR IT WITH (two healthy sides that go well). "
            "Warm tone. No medical advice, no weight-loss promises."
        )
    else:
        ask = (
            "You are a friendly nutrition assistant. Estimate the calories for "
            f"{portion} of {food} as a range, in 2-3 short friendly sentences. "
            "Label it an estimate. No medical advice, no weight-loss promises."
        )
    response = client().chat.completions.create(
        model=TEXT_MODEL,
        messages=[{"role": "user", "content": ask}],
    )
    return response.choices[0].message.content


st.title("🥗 Healthy Bites Smart Plate")
st.write(
    "Snap your meal, see what is on your plate — estimated calories, "
    "a balance score and simple healthy tips."
)
st.caption(DISCLAIMER)

mode = st.radio(
    "Choose",
    ["Free Scan", "Premium Smart Plate (access code)"],
    horizontal=True,
)

premium = False
if mode.startswith("Premium"):
    code = st.text_input("Your access code", type="password")
    expected = st.secrets.get("ACCESS_CODE", "")
    if code and expected and code.strip() == expected.strip():
        premium = True
        st.success("Premium unlocked — full breakdown, swaps and recipe ideas.")
    elif code:
        st.error("That code does not look right. Please check and try again.")
    else:
        st.info(
            "Premium gives the full nutrition breakdown, points-style estimate, "
            "healthier swaps and recipe ideas. Get your access code from our "
            f"store: {STORE_LINK}"
        )

if mode == "Free Scan" or premium:
    tab_photo, tab_calc = st.tabs(["📸 Photo Scan", "🧮 Calculator"])

    with tab_photo:
        photo = st.file_uploader(
            "Upload a photo of your meal", type=["jpg", "jpeg", "png"]
        )
        if photo is not None:
            st.image(photo, caption="Your plate", width=340)
            if st.button("Scan my plate"):
                with st.spinner("Looking at your plate..."):
                    try:
                        result = scan_photo(photo.getvalue(), premium)
                        st.markdown(result)
                        st.caption(DISCLAIMER)
                        if not premium:
                            st.info(
                                "Want the full breakdown, points-style estimate, "
                                "healthier swaps and recipe ideas? Premium Smart "
                                f"Plate is in our store: {STORE_LINK}"
                            )
                    except Exception:
                        st.error(
                            "Sorry, the scan did not work this time. "
                            "Please try a clearer photo."
                        )

    with tab_calc:
        food = st.text_input("Food name", placeholder="e.g. grilled chicken breast")
        portion = st.text_input("Portion", placeholder="e.g. 150g, 1 cup, 2 slices")
        if st.button("Calculate"):
            if food.strip() and portion.strip():
                with st.spinner("Estimating..."):
                    try:
                        st.markdown(calculate(food.strip(), portion.strip(), premium))
                        st.caption(DISCLAIMER)
                    except Exception:
                        st.error("Sorry, that did not work. Please try again.")
            else:
                st.warning("Please write the food and the portion.")

    if premium:
        st.markdown("---")
        st.markdown("### 📚 From Healthy Bites & Echoes Of Gratitude")
        st.markdown(
            f"- [WW Recipes Bundle 2026]({WW_BUNDLE_LINK}) — "
            "easy, family-friendly recipes with points-style planning\n"
            f"- [The Diabetic-Friendly Kitchen]({KITCHEN_LINK}) — "
            "125 original recipes with photos"
        )

st.markdown("---")
st.caption("Healthy Bites • Echoes Of Gratitude — planners & digital products for mindful living")
