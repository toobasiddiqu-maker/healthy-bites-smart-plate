import base64
import io
import re
import os

from PIL import Image

import streamlit as st
from groq import Groq

# Healthy Bites Smart Plate
# Free: photo scan (basic estimate) + manual calculator
# Premium (access code from Gumroad): full breakdown, swaps, recipe ideas
# Estimates only - not medical advice.

VISION_MODEL = "qwen/qwen3.8-27b"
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
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:wght@600;700&family=Inter:wght@400;500;600;700&display=swap');
    .stApp {
        background: linear-gradient(180deg, #FBF6EC 0%, #EEF5E6 55%, #F7F3EA 100%);
        font-family: 'Inter', sans-serif;
    }
    h1, h2, h3 { color: #1E4D2B !important; font-family: 'Fraunces', serif !important; }
    [data-testid="stImage"] img { border-radius: 24px; box-shadow: 0 10px 28px rgba(30,77,43,0.18); }
    .brandline {
        text-align: center; letter-spacing: 0.35em; font-size: 0.8rem;
        font-weight: 700; color: #B8860B; text-transform: uppercase; margin-top: 0.6rem;
    }
    .maintitle {
        text-align: center; font-family: 'Fraunces', serif; font-size: 2.9rem;
        color: #14532D; margin: 0.1rem 0 0.2rem 0; line-height: 1.12;
    }
    .subtitle { text-align: center; color: #4A5D4E; font-size: 1.08rem; margin-bottom: 0.4rem; }
    .chips { text-align: center; margin: 0.5rem 0 1.1rem 0; }
    .chip {
        display: inline-block; background: white; color: #1E4D2B;
        border: 1.5px solid #B9D8B4; border-radius: 999px;
        padding: 0.34rem 1rem; margin: 0.18rem; font-size: 0.9rem;
        font-weight: 600; box-shadow: 0 2px 8px rgba(30,77,43,0.08);
    }
    .card {
        background: white; border-radius: 22px; padding: 1.2rem 1.1rem;
        border: 1.5px solid #DCE9D4; text-align: center; height: 100%;
        box-shadow: 0 6px 20px rgba(30,77,43,0.08);
    }
    .card .icon { font-size: 2.1rem; }
    .card h4 { color: #14532D; margin: 0.35rem 0 0.25rem 0; font-family: 'Fraunces', serif; }
    .card p { color: #55665A; font-size: 0.93rem; margin: 0; }
    .dash {
        background: linear-gradient(135deg, #14532D, #2E7D46);
        border-radius: 26px; padding: 1.4rem 1.5rem; color: white;
        border: 2px solid rgba(255,201,26,0.55);
        box-shadow: 0 12px 30px rgba(20,83,45,0.28);
    }
    .dash h3 { color: #FFE9A8 !important; margin-top: 0; }
    .dash .big { font-size: 2.4rem; font-weight: 700; line-height: 1.1; }
    .dash .lbl { color: #CDE8C9; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.12em; }
    .stButton > button {
        background: linear-gradient(135deg, #E86A17, #F59E0B); color: white;
        border-radius: 999px; border: none; padding: 0.65rem 2.2rem;
        font-weight: 700; font-size: 1.02rem;
        box-shadow: 0 6px 18px rgba(232,106,23,0.35);
    }
    .stButton > button:hover { background: linear-gradient(135deg, #D95D0E, #E86A17); color: white; }
    [data-testid="stFileUploader"] section {
        border: 2.5px dashed #57A773 !important; border-radius: 20px;
        background: rgba(255,255,255,0.8); padding: 1.1rem;
    }
    [data-testid="stTabs"] button { font-size: 1.08rem; font-weight: 700; }
    [data-testid="stMetric"] {
        background: white; border-radius: 18px; padding: 0.8rem 1rem;
        border: 1.5px solid #DCE9D4; box-shadow: 0 4px 14px rgba(30,77,43,0.07);
    }
    .stAlert { border-radius: 16px; }
    .stProgress > div > div > div { background: linear-gradient(90deg, #57A773, #F59E0B); }
    </style>
    """,
    unsafe_allow_html=True,
)


def client():
    return Groq(api_key=st.secrets["GROQ_API_KEY"])


def show_image(path, caption=None):
    if os.path.exists(path):
        st.image(path, caption=caption, use_container_width=True)


def prepare_image(image_bytes):
    # Resize + convert to JPEG so any phone photo works with the vision model.
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


def scan_photo(image_bytes, premium):
    b64 = prepare_image(image_bytes)
    if premium:
        ask = (
            "You are a friendly nutrition assistant. Look at this meal photo and reply "
            "in simple English. Put each section heading in bold markdown on its own line, exactly like this:\n"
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
            "in simple English. Put each section heading in bold markdown on its own line, exactly like this:\n"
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




def _num(pattern, text):
    m = re.search(pattern, text, re.IGNORECASE)
    return m.group(1).strip() if m else None


def render_dashboard(result, premium):
    """Turn the AI text result into a visual dashboard, like the listing image."""
    kcal = _num(r"Calories:\s*([0-9]+\s*[\-\u2013]\s*[0-9]+|[0-9]+)", result) or _num(
        r"ESTIMATED CALORIES:\**\s*([0-9]+\s*[\-\u2013]\s*[0-9]+|[0-9]+)", result
    )
    score = _num(r"PLATE SCORE:\**\s*([0-9]+(?:\.[0-9]+)?)\s*/\s*10", result)
    protein = _num(r"Protein:\s*([0-9]+\s*g)", result)
    carbs = _num(r"Carbs:\s*([0-9]+\s*g)", result)
    fat = _num(r"Fat:\s*([0-9]+\s*g)", result)
    fibre = _num(r"Fibre:\s*([0-9]+\s*g)", result)
    points = _num(r"POINTS-STYLE ESTIMATE:\**\s*(?:Approx\.?\s*)?([0-9]+)", result)
    if not kcal and not score:
        return False
    score_f = float(score) if score else 0
    bar = int(score_f * 10)
    boxes = ""
    for icon, label, val, color in [
        ("🍗", "Protein", protein, "#E86A17"),
        ("🌾", "Carbs", carbs, "#F59E0B"),
        ("💧", "Fat", fat, "#57A773"),
        ("🌿", "Fibre", fibre, "#2E7D46"),
    ]:
        if val:
            boxes += (
                f'<div style="flex:1;min-width:120px;background:white;border-radius:18px;'
                f'padding:0.9rem 1rem;border:1.5px solid #DCE9D4;">'
                f'<div style="color:#55665A;font-size:0.9rem;">{icon} {label}</div>'
                f'<div style="font-size:1.7rem;font-weight:700;color:#14532D;">{val}</div>'
                f'<div style="height:6px;background:#EEF2E6;border-radius:99px;margin-top:0.4rem;">'
                f'<div style="height:6px;width:65%;background:{color};border-radius:99px;"></div>'
                f"</div></div>"
            )
    points_html = ""
    if points:
        points_html = (
            f'<span style="display:inline-block;background:#FFF3E0;color:#B35C00;'
            f'border:1.5px solid #F5C07A;border-radius:999px;padding:0.3rem 1rem;'
            f'font-weight:700;margin-top:0.6rem;">⭐ Points-style estimate: {points} '
            f"(estimate only)</span>"
        )
    st.markdown(
        f"""
        <div style="background:white;border-radius:26px;padding:1.4rem 1.5rem;
                    border:1.5px solid #DCE9D4;box-shadow:0 10px 28px rgba(30,77,43,0.12);
                    margin:0.6rem 0 1rem 0;">
            <div style="display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;">
                <div>
                    <div style="font-size:2.6rem;font-weight:800;color:#14532D;line-height:1;">
                        {kcal or "—"} <span style="font-size:1.1rem;color:#55665A;">kcal</span>
                    </div>
                    <div style="color:#55665A;">Estimated calories</div>
                </div>
                <div style="text-align:right;">
                    <div style="color:#55665A;">Plate Score</div>
                    <div style="font-size:2rem;font-weight:800;color:#14532D;">{score or "—"}/10 🌿</div>
                </div>
            </div>
            <div style="height:12px;background:#EEF2E6;border-radius:99px;margin:0.9rem 0 0.3rem 0;">
                <div style="height:12px;width:{bar}%;border-radius:99px;
                            background:linear-gradient(90deg,#F59E0B,#57A773);"></div>
            </div>
            <div style="display:flex;justify-content:space-between;color:#55665A;font-size:0.85rem;">
                <span>Needs balance</span><span>Great choice</span>
            </div>
            {points_html}
            <div style="display:flex;gap:0.7rem;flex-wrap:wrap;margin-top:1rem;">{boxes}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return True


# ---------- Hero ----------
show_image("hero.jpg")
st.markdown('<div class="brandline">Healthy Bites</div>', unsafe_allow_html=True)
st.markdown('<div class="maintitle">🥗 Smart Plate</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Your food, decoded by AI — snap your meal and see '
    "estimated calories, a balance score and simple healthy tips.</div>",
    unsafe_allow_html=True,
)
st.markdown(
    """
    <div class="chips">
        <span class="chip">📸 Photo Scan</span>
        <span class="chip">🔥 Calorie Estimate</span>
        <span class="chip">⚖️ Plate Score</span>
        <span class="chip">🧮 Calculator</span>
        <span class="chip">💡 Healthy Tips</span>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(DISCLAIMER)

# ---------- Tool ----------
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
            st.image(photo, caption="Your plate", width=360)
            if st.button("Scan my plate"):
                with st.spinner("Looking at your plate..."):
                    try:
                        result = scan_photo(photo.getvalue(), premium)
                        render_dashboard(result, premium)
                        st.markdown(result)
                        st.caption(DISCLAIMER)
                        if not premium:
                            st.info(
                                "Want the full breakdown, points-style estimate, "
                                "healthier swaps and recipe ideas? Premium Smart "
                                f"Plate is in our store: {STORE_LINK}"
                            )
                    except Exception as e:
                        st.error(
                            "Sorry, the scan did not work this time. "
                            "Please try a clearer photo."
                        )
                        with st.expander("Technical detail"):
                            st.code(str(e))

    with tab_calc:
        food = st.text_input("Food name", placeholder="e.g. grilled chicken breast")
        portion = st.text_input("Portion", placeholder="e.g. 150g, 1 cup, 2 slices")
        if st.button("Calculate"):
            if food.strip() and portion.strip():
                with st.spinner("Estimating..."):
                    try:
                        st.markdown(calculate(food.strip(), portion.strip(), premium))
                        st.caption(DISCLAIMER)
                    except Exception as e:
                        st.error("Sorry, that did not work. Please try again.")
                        with st.expander("Technical detail"):
                            st.code(str(e))
            else:
                st.warning("Please write the food and the portion.")

# ---------- How it works ----------
st.markdown("## How Smart Plate Works")
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(
        '<div class="card"><div class="icon">📸</div><h4>1. Snap</h4>'
        "<p>Take a photo of your meal — breakfast, lunch, dinner or a snack.</p></div>",
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        '<div class="card"><div class="icon">🔍</div><h4>2. Scan</h4>'
        "<p>AI reads your plate and estimates calories and balance in seconds.</p></div>",
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        '<div class="card"><div class="icon">💡</div><h4>3. Improve</h4>'
        "<p>Get one simple tip — or Premium swaps and recipe ideas.</p></div>",
        unsafe_allow_html=True,
    )

# ---------- Example dashboard ----------
st.markdown("## What Your Result Looks Like")
st.markdown(
    """
    <div class="dash">
        <h3>🍽️ Example Plate — Grilled Chicken Bowl</h3>
        <span class="lbl">Estimated calories</span>
        <div class="big">520–610 kcal</div>
        <span class="lbl">Plate score</span>
        <div class="big">8 / 10 ⭐</div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.write("")
m1, m2, m3, m4 = st.columns(4)
m1.metric("🔥 Calories", "565 kcal", "estimate")
m2.metric("🍗 Protein", "42g")
m3.metric("🍞 Carbs", "48g")
m4.metric("🥑 Fat", "18g")
st.write("**Plate balance** — protein, fibre and colour")
st.progress(0.8)
st.caption("Example only. Your scan is estimated from your own photo.")

# ---------- Gallery ----------
st.markdown("## What Can It Scan?")
g1, g2, g3 = st.columns(3)
with g1:
    show_image("bowl.jpg", "🥗 Salad & grain bowls")
with g2:
    show_image("breakfast.jpg", "🍳 Healthy breakfasts")
with g3:
    show_image("smoothie.jpg", "🥤 Smoothies & snacks")

# ---------- Free vs Premium ----------
st.markdown("## Free vs Premium")
f1, f2 = st.columns(2)
with f1:
    st.markdown(
        '<div class="card"><div class="icon">🆓</div><h4>Free Scan</h4>'
        "<p>Photo scan with calorie estimate<br>Plate score out of 10<br>"
        "One healthy tip<br>Manual calculator</p></div>",
        unsafe_allow_html=True,
    )
with f2:
    st.markdown(
        '<div class="card"><div class="icon">⭐</div><h4>Premium Smart Plate</h4>'
        "<p>Full nutrition breakdown<br>Points-style estimate<br>"
        "3 healthier swaps<br>3 recipe ideas + our food books</p></div>",
        unsafe_allow_html=True,
    )
st.write("")
st.markdown(f"Get Premium access in our store: {STORE_LINK}")

# ---------- FAQ ----------
st.markdown("## Questions")
with st.expander("Is the calorie count exact?"):
    st.write(
        "No — it is a smart estimate from your photo. Portions and cooking "
        "oils change the real number, so use it as a guide, not a lab result."
    )
with st.expander("Do you store my photos?"):
    st.write(
        "Your photo is only used to create your result in this session. "
        "We do not save your photos or personal details."
    )
with st.expander("Is this medical advice?"):
    st.write(
        "No. Smart Plate is for everyday food awareness. For diabetes, "
        "bariatric or any medical nutrition plan, please follow your "
        "doctor or dietitian."
    )

if premium:
    st.markdown("## 📚 From Healthy Bites & Echoes Of Gratitude")
    st.markdown(
        f"- [WW Recipes Bundle 2026]({WW_BUNDLE_LINK}) — "
        "easy, family-friendly recipes with points-style planning\n"
        f"- [The Diabetic-Friendly Kitchen]({KITCHEN_LINK}) — "
        "125 original recipes with photos"
    )

st.markdown("---")
st.caption(
    "Healthy Bites • Echoes Of Gratitude — planners & digital products "
    "for mindful living"
)
