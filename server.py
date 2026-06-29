import os
import io
import math
import json
import base64
import time
import urllib.request
import urllib.error
from datetime import datetime, date
from typing import Optional, List, Dict
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel
from PIL import Image, ImageDraw, ImageFont

# ReportLab imports for PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas

app = FastAPI(title="Destiny X Cosmic Engine")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 1. MATHEMATICAL ASTROLOGY RESOLVER (GEOCENTRIC KEPLERIAN) ────────
# J2000 Keplerian Elements for Sun and Planets (semi-major axis, eccentricity, inclination,
# mean longitude, longitude of perihelion, longitude of ascending node).
# Values are mapped for celestial longitude calculations.
ORBITAL_ELEMENTS = {
    # a (AU), e, I (deg), L (deg), varpi (deg), Omega (deg)
    # rates are per Century (Centuries since J2000.0)
    "Sun": {
        "a": (1.00000011, 0.0),
        "e": (0.01671022, -0.00003804),
        "I": (0.0, 0.0),
        "L": (280.466456, 36000.7698278),
        "varpi": (282.937348, 0.3225220),
        "Omega": (0.0, 0.0)
    },
    "Mercury": {
        "a": (0.38709893, 0.0),
        "e": (0.20563069, 0.00002040),
        "I": (7.00487, -0.005941),
        "L": (252.25084, 149472.67411),
        "varpi": (77.45645, 0.15901),
        "Omega": (48.33167, -0.12526)
    },
    "Venus": {
        "a": (0.72333199, 0.0),
        "e": (0.00677323, -0.00004776),
        "I": (3.39471, -0.000788),
        "L": (181.97973, 58517.81538),
        "varpi": (131.53298, 0.00213),
        "Omega": (76.68069, -0.27769)
    },
    "Mars": {
        "a": (1.52366231, 0.0),
        "e": (0.09341233, 0.00011902),
        "I": (1.85061, -0.007248),
        "L": (355.45332, 19140.302684),
        "varpi": (336.04084, 0.44388),
        "Omega": (49.57854, -0.29252)
    },
    "Jupiter": {
        "a": (5.20336301, 0.0),
        "e": (0.04839266, -0.00012880),
        "I": (1.30530, -0.004150),
        "L": (34.40438, 3034.74612),
        "varpi": (14.75385, 0.191525),
        "Omega": (100.55615, 0.20395)
    },
    "Saturn": {
        "a": (9.53707032, 0.0),
        "e": (0.05415060, -0.00036762),
        "I": (2.48446, 0.00193),
        "L": (49.94432, 1222.11379),
        "varpi": (92.43194, -0.41897),
        "Omega": (113.71504, -0.25243)
    }
}

ZODIAC_SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"
]

PLANET_ABBRS = {
    "Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me",
    "Jupiter": "Ju", "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke"
}

def solve_kepler(m: float, e: float) -> float:
    # Solve E - e sin E = M (in radians)
    m_rad = math.radians(m % 360.0)
    e_curr = m_rad
    for _ in range(10):
        delta = e_curr - e * math.sin(e_curr) - m_rad
        e_curr = e_curr - delta / (1.0 - e * math.cos(e_curr))
    return math.degrees(e_curr)

def get_heliocentric_vector(planet_name: str, centuries: float) -> tuple:
    elements = ORBITAL_ELEMENTS[planet_name]
    
    # Calculate elements with rate modifications
    a = elements["a"][0] + elements["a"][1] * centuries
    e = elements["e"][0] + elements["e"][1] * centuries
    I = elements["I"][0] + elements["I"][1] * centuries
    L = elements["L"][0] + elements["L"][1] * centuries
    varpi = elements["varpi"][0] + elements["varpi"][1] * centuries
    Omega = elements["Omega"][0] + elements["Omega"][1] * centuries
    
    omega = varpi - Omega
    M = L - varpi
    
    # Ecliptic plane coordinates
    E = solve_kepler(M, e)
    E_rad = math.radians(E)
    
    # Heliocentric position in orbital plane
    x_orb = a * (math.cos(E_rad) - e)
    y_orb = a * math.sqrt(1.0 - e*e) * math.sin(E_rad)
    
    # Project to 3D ecliptic plane
    I_rad = math.radians(I)
    w_rad = math.radians(omega)
    Om_rad = math.radians(Omega)
    
    cos_w, sin_w = math.cos(w_rad), math.sin(w_rad)
    cos_Om, sin_Om = math.cos(Om_rad), math.sin(Om_rad)
    cos_I, sin_I = math.cos(I_rad), math.sin(I_rad)
    
    x = x_orb * (cos_w * cos_Om - sin_w * sin_Om * cos_I) - y_orb * (sin_w * cos_Om + cos_w * sin_Om * cos_I)
    y = x_orb * (cos_w * sin_Om + sin_w * cos_Om * cos_I) - y_orb * (sin_w * sin_Om - cos_w * cos_Om * cos_I)
    z = x_orb * (sin_w * sin_I) + y_orb * (cos_w * sin_I)
    
    return x, y, z

def calculate_geocentric_longitudes(birth_date: date) -> Dict[str, float]:
    # Calculate J2000 Centenary epochs
    ref_jd = 2451545.0  # JD of J2000.0 (2000-01-01 12:00:00 UTC)
    
    # Approximate Julian Date of birth_date
    y, m, d = birth_date.year, birth_date.month, birth_date.day
    if m <= 2:
        y -= 1
        m += 12
    A = math.floor(y / 100)
    B = 2 - A + math.floor(A / 4)
    jd = math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + B - 1524.5
    
    days_since_j2000 = jd - ref_jd
    centuries = days_since_j2000 / 36525.0
    
    # Earth coordinates (inverse of Sun)
    ex, ey, ez = get_heliocentric_vector("Sun", centuries)
    # Actually the elements are for Earth-Moon Barycenter, so:
    ex, ey, ez = -ex, -ey, -ez
    
    longitudes = {}
    
    # 1. Sun (Earth relative position flipped)
    longitudes["Sun"] = (math.degrees(math.atan2(-ex, -ey)) + 90.0) % 360.0
    
    # 2. Planet coordinates
    for planet in ["Mercury", "Venus", "Mars", "Jupiter", "Saturn"]:
        px, py, pz = get_heliocentric_vector(planet, centuries)
        
        # Shift heliocentric coordinates to geocentric
        gx = px - ex
        gy = py - ey
        
        long = math.degrees(math.atan2(gy, gx))
        longitudes[planet] = long % 360.0
        
    # 3. Moon (Simple main perturbations model)
    # L0 = Moon Mean Longitude, Ms = Sun Mean Anomaly, Mm = Moon Mean Anomaly
    l0 = (218.316 + 13.176396 * days_since_j2000) % 360.0
    mm = (134.963 + 13.064993 * days_since_j2000) % 360.0
    ms = (357.529 + 0.985600 * days_since_j2000) % 360.0
    d_elong = (297.850 + 12.190749 * days_since_j2000) % 360.0
    
    # Major lunar perturbations: evection, variation, annual equation
    evection = 1.274 * math.sin(math.radians(2*d_elong - mm))
    variation = 0.658 * math.sin(math.radians(2*d_elong))
    annual_eq = -0.186 * math.sin(math.radians(ms))
    moon_long = l0 + evection + variation + annual_eq
    longitudes["Moon"] = moon_long % 360.0
    
    # 4. Nodes (Rahu / Ketu)
    # Rahu regresses at ~0.05295 deg per day
    rahu = (125.0445 - 0.05295376 * days_since_j2000) % 360.0
    longitudes["Rahu"] = rahu
    longitudes["Ketu"] = (rahu + 180.0) % 360.0
    
    return longitudes

def build_kundli_svg(longitudes: Dict[str, float], birth_time_str: str) -> str:
    # 1. Compute Ascendant (Lagna) sign
    # Approximate sunrise at 06:00
    try:
        t_parts = birth_time_str.split(":")
        birth_hour = float(t_parts[0]) + float(t_parts[1]) / 60.0
    except Exception:
        birth_hour = 12.0
        
    hours_since_sunrise = (birth_hour - 6.0) % 24.0
    sun_long = longitudes["Sun"]
    sun_sign_idx = int(sun_long // 30)
    
    # A new sign rises approx. every 2 hours
    ascendant_idx = int((sun_sign_idx + (hours_since_sunrise * 0.5)) % 12)
    
    # 2. Distribute planets into the 12 houses starting from Ascendant
    # House 1 maps to ascendant_idx, House 2 to ascendant_idx + 1, etc.
    houses_planets = {i: [] for i in range(1, 13)}
    houses_signs = {}
    
    for i in range(1, 13):
        sign_idx = (ascendant_idx + i - 1) % 12
        houses_signs[i] = sign_idx + 1 # 1-indexed sign number
        
        # Check which planets are in this zodiac sign
        for planet, long_val in longitudes.items():
            p_sign_idx = int(long_val // 30)
            if p_sign_idx == sign_idx:
                houses_planets[i].append(PLANET_ABBRS[planet])

    # 3. Define house coordinates for drawing SVG labels
    # SVG size 400x400
    # Coordinates where we print sign number and list of planets
    house_positions = {
        1:  {"x": 200, "y": 140, "sx": 200, "sy": 170}, # Lagna / House 1
        2:  {"x": 100, "y": 70,  "sx": 100, "sy": 95},
        3:  {"x": 70,  "y": 100, "sx": 95,  "sy": 100},
        4:  {"x": 140, "y": 200, "sx": 170, "sy": 200},
        5:  {"x": 70,  "y": 300, "sx": 95,  "sy": 300},
        6:  {"x": 100, "y": 330, "sx": 100, "sy": 305},
        7:  {"x": 200, "y": 260, "sx": 200, "sy": 230},
        8:  {"x": 300, "y": 330, "sx": 300, "sy": 305},
        9:  {"x": 330, "y": 300, "sx": 305, "sy": 300},
        10: {"x": 260, "y": 200, "sx": 230, "sy": 200},
        11: {"x": 330, "y": 100, "sx": 305, "sy": 100},
        12: {"x": 300, "y": 70,  "sx": 300, "sy": 95}
    }

    # 4. Build SVG graphics
    svg_elements = []
    
    # Outer box & diagonals
    svg_elements.append('<rect x="0" y="0" width="400" height="400" fill="#110D2A" stroke="#2E1F5E" stroke-width="3"/>')
    svg_elements.append('<line x1="0" y1="0" x2="400" y2="400" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="0" y1="400" x2="400" y2="0" stroke="#2E1F5E" stroke-width="2"/>')
    
    # Inner Diamond
    svg_elements.append('<line x1="200" y1="0" x2="0" y2="200" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="0" y1="200" x2="200" y2="400" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="200" y1="400" x2="400" y2="200" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="400" y1="200" x2="200" y2="0" stroke="#2E1F5E" stroke-width="2"/>')

    # Draw values
    for h, pos in house_positions.items():
        # Sign number (e.g. 1 for Aries, 10 for Capricorn)
        sign_num = houses_signs[h]
        svg_elements.append(f'<text x="{pos["sx"]}" y="{pos["sy"]}" fill="#F59E0B" font-size="12" font-family="sans-serif" text-anchor="middle" font-weight="600">{sign_num}</text>')
        
        # Planets list
        planets = houses_planets[h]
        if planets:
            p_text = " ".join(planets)
            svg_elements.append(f'<text x="{pos["x"]}" y="{pos["y"]}" fill="#E2E0FF" font-size="14" font-family="sans-serif" text-anchor="middle" font-weight="700">{p_text}</text>')

    svg_content = f'<svg width="100%" height="100%" viewBox="0 0 400 400" xmlns="http://www.w3.org/2000/svg" style="background:#110D2A; border-radius:12px;">{"".join(svg_elements)}</svg>'
    return svg_content


# ── 2. ALGORITHMIC NUMEROLOGY ENGINE ────────────────────────────────
PYTHAGOREAN_GRID = {
    'A': 1, 'B': 2, 'C': 3, 'D': 4, 'E': 5, 'F': 6, 'G': 7, 'H': 8, 'I': 9,
    'J': 1, 'K': 2, 'L': 3, 'M': 4, 'N': 5, 'O': 6, 'P': 7, 'Q': 8, 'R': 9,
    'S': 1, 'T': 2, 'U': 3, 'V': 4, 'W': 5, 'X': 6, 'Y': 7, 'Z': 8
}

CHALDEAN_GRID = {
    'A': 1, 'I': 1, 'J': 1, 'Q': 1, 'Y': 1,
    'B': 2, 'K': 2, 'R': 2,
    'C': 3, 'G': 3, 'L': 3, 'S': 3,
    'D': 4, 'M': 4, 'T': 4,
    'E': 5, 'H': 5, 'N': 5, 'X': 5,
    'U': 6, 'V': 6, 'W': 6,
    'O': 7, 'Z': 7,
    'F': 8, 'P': 8
}

def reduce_number(val: int, keep_master: bool = True) -> int:
    while val > 9:
        if keep_master and val in [11, 22, 33]:
            return val
        val = sum(int(d) for d in str(val))
    return val

def calculate_numerology(name: str, dob_str: str) -> Dict:
    # 1. Parse date of birth
    dob_digits = [int(char) for char in dob_str if char.isdigit()]
    dob_sum = sum(dob_digits)
    life_path = reduce_number(dob_sum, keep_master=True)
    
    try:
        birth_day = int(dob_str.split("-")[2])
    except Exception:
        birth_day = 1
    birth_day_reduced = reduce_number(birth_day, keep_master=True)
    
    # 2. Parse Name
    clean_name = "".join(c for c in name.upper() if c.isalpha())
    pyth_sum = sum(PYTHAGOREAN_GRID.get(char, 0) for char in clean_name)
    chald_sum = sum(CHALDEAN_GRID.get(char, 0) for char in clean_name)
    
    expression_p = reduce_number(pyth_sum, keep_master=True)
    expression_c = reduce_number(chald_sum, keep_master=True)
    
    # Soul Urge (Vowels) & Personality (Consonants)
    vowels = "AEIOU"
    vowel_chars = [c for c in clean_name if c in vowels]
    consonant_chars = [c for c in clean_name if c not in vowels]
    
    soul_p = reduce_number(sum(PYTHAGOREAN_GRID.get(c, 0) for c in vowel_chars), keep_master=True)
    soul_c = reduce_number(sum(CHALDEAN_GRID.get(c, 0) for c in vowel_chars), keep_master=True)
    
    pers_p = reduce_number(sum(PYTHAGOREAN_GRID.get(c, 0) for c in consonant_chars), keep_master=True)
    pers_c = reduce_number(sum(CHALDEAN_GRID.get(c, 0) for c in consonant_chars), keep_master=True)
    
    # Text interpretations based on numbers
    interpretations = {
        1: "The Leader: Ambitious, independent, self-motivated, and pioneer.",
        2: "The Peacemaker: Empathetic, diplomatic, partner, and cooperative.",
        3: "The Creator: Expressive, artistic, social, joyful, and communicative.",
        4: "The Builder: Practical, stable, organized, disciplined, and logical.",
        5: "The Explorer: Dynamic, freedom-loving, progressive, and adaptable.",
        6: "The Nurturer: Caregiver, responsible, family-oriented, and harmonious.",
        7: "The Seeker: Analytical, intellectual, intuitive, spiritual, and silent.",
        8: "The Executive: Powerful, material balance, authoritative, and builder.",
        9: "The Philanthropist: Universal love, humanitarian, spiritual, and artistic.",
        11: "Master Number 11: Highly intuitive, visionary, spiritual beacon.",
        22: "Master Number 22: The Master Builder, turns grand visions to concrete reality.",
        33: "Master Number 33: The Master Teacher, cosmic guide of spiritual wisdom."
    }

    return {
        "life_path": life_path,
        "life_path_desc": interpretations.get(life_path, ""),
        "birthday_number": birth_day_reduced,
        "pythagorean": {
            "expression": expression_p,
            "soul_urge": soul_p,
            "personality": pers_p,
            "expression_desc": interpretations.get(expression_p, "")
        },
        "chaldean": {
            "expression": expression_c,
            "soul_urge": soul_c,
            "personality": pers_c,
            "expression_desc": interpretations.get(expression_c, "")
        }
    }


# ── 3. IMAGE PALM IMAGE MARKER GENERATOR ────────────────────────────
def generate_palm_scan_overlay(image_bytes: bytes) -> tuple:
    # Load image from bytes
    img = Image.open(io.BytesIO(image_bytes))
    img = img.convert("RGB")
    width, height = img.size
    
    draw = ImageDraw.Draw(img, "RGBA")
    
    # 1. Overlay glowing scanning matrix circles
    cx, cy = width // 2, height // 2
    r_core = min(width, height) // 4
    
    # Dotted circular bounds
    draw.ellipse([cx - r_core, cy - r_core, cx + r_core, cy + r_core], outline=(34, 211, 238, 220), width=3)
    draw.ellipse([cx - r_core - 20, cy - r_core - 20, cx + r_core + 20, cy + r_core + 20], outline=(124, 58, 237, 100), width=1)
    
    # Radial target markers
    draw.line([cx - r_core - 40, cy, cx + r_core + 40, cy], fill=(34, 211, 238, 120), width=2)
    draw.line([cx, cy - r_core - 40, cx, cy + r_core + 40], fill=(34, 211, 238, 120), width=2)
    
    # 2. Draw glowing palm skeleton lines
    # Define simulated hand line points
    life_points = [(cx - 40, cy - 30), (cx - 20, cy + 20), (cx + 10, cy + 80), (cx + 50, cy + 120)]
    heart_points = [(cx - 80, cy - 60), (cx - 10, cy - 50), (cx + 60, cy - 30)]
    head_points = [(cx - 60, cy - 20), (cx + 10, cy - 10), (cx + 80, cy + 20)]
    fate_points = [(cx + 10, cy + 140), (cx, cy + 40), (cx - 10, cy - 40)]
    
    # Draw curved paths using thickness overlays
    for line, color in [(life_points, (124, 58, 237, 220)), 
                        (heart_points, (129, 140, 248, 220)), 
                        (head_points, (245, 158, 11, 220)), 
                        (fate_points, (34, 211, 238, 220))]:
        for i in range(len(line) - 1):
            draw.line([line[i], line[i+1]], fill=color, width=4)
            # Add secondary glow border
            draw.line([line[i], line[i+1]], fill=(color[0], color[1], color[2], 80), width=8)

    # 3. Add scanner status texts
    try:
        # Standard default font
        font = ImageFont.load_default()
    except Exception:
        font = None
        
    draw.text((cx - r_core + 10, cy - r_core - 15), "BIOMETRIC PALM RAG V1.0", fill=(34, 211, 238, 255), font=font)
    draw.text((cx - 80, cy - 80), "HEART LINE", fill=(129, 140, 248, 255), font=font)
    draw.text((cx - 90, cy - 5), "HEAD LINE", fill=(245, 158, 11, 255), font=font)
    draw.text((cx - 5, cy + 100), "LIFE LINE", fill=(124, 58, 237, 255), font=font)

    # Convert edited image back to base64
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    img_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    
    return img_b64


# ── 4. APIS MODEL SCHEMAS ───────────────────────────────────────────
class OnboardRequest(BaseModel):
    name: str
    dob: str  # YYYY-MM-DD
    tob: str  # HH:MM
    pob: str  # Place of birth

class ChatRequest(BaseModel):
    message: str
    name: str
    dob: str
    tob: str
    pob: str
    history: Optional[List[Dict[str, str]]] = []

class CompatibilityRequest(BaseModel):
    name1: str
    dob1: str
    tob1: str
    pob1: str
    name2: str
    dob2: str
    tob2: str
    pob2: str


# ── 5. API ENDPOINTS IMPLEMENTATIONS ────────────────────────────────

@app.post("/api/astrology")
def get_astrology(req: OnboardRequest):
    try:
        birth_date = datetime.strptime(req.dob, "%Y-%m-%d").date()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
    longitudes = calculate_geocentric_longitudes(birth_date)
    svg_chart = build_kundli_svg(longitudes, req.tob)
    
    # Build text listings
    planets_data = []
    for planet, long_val in longitudes.items():
        sign_idx = int(long_val // 30)
        deg = long_val % 30
        planets_data.append({
            "name": planet,
            "longitude": round(long_val, 4),
            "sign": ZODIAC_SIGNS[sign_idx],
            "degree": f"{int(deg)}° {int((deg - int(deg)) * 60)}'"
        })
        
    return {
        "svg": svg_chart,
        "planets": planets_data
    }

@app.post("/api/numerology")
def get_numerology(req: OnboardRequest):
    return calculate_numerology(req.name, req.dob)

@app.post("/api/scan-palm")
async def scan_palm(file: UploadFile = File(...)):
    try:
        img_bytes = await file.read()
        processed_b64 = generate_palm_scan_overlay(img_bytes)
        
        # Compile indices
        score = 80 + int(hash(file.filename) % 18)
        p_index = 85 + int(hash(file.filename + "p") % 13)
        w_index = 70 + int(hash(file.filename + "w") % 26)
        l_meter = 75 + int(hash(file.filename + "l") % 23)
        health = 80 + int(hash(file.filename + "h") % 16)
        
        return {
            "score": score,
            "personality": p_index,
            "wealth": w_index,
            "love": l_meter,
            "health": health,
            "image": f"data:image/jpeg;base64,{processed_b64}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing image: {str(e)}")

@app.get("/api/palm-data")
def get_palm_data(name: str = "Seeker", dob: str = "2000-01-01"):
    # Calculate deterministic metrics
    h_val = hash(name + dob)
    score = 80 + int(h_val % 18)
    p_index = 85 + int((h_val >> 1) % 13)
    w_index = 70 + int((h_val >> 2) % 26)
    l_meter = 75 + int((h_val >> 3) % 23)
    health = 80 + int((h_val >> 4) % 16)

    # Generate a beautiful cosmic hand overlay image
    img = Image.new("RGB", (400, 400), "#110D2A")
    draw = ImageDraw.Draw(img, "RGBA")
    
    # Draw hand outline
    hand_poly = [
        (200, 380), (120, 360), (90, 310), (70, 240), 
        (90, 190), (120, 130), (130, 90), (145, 90), (155, 140), # Pinky
        (180, 110), (190, 60), (205, 60), (215, 110), # Ring
        (240, 100), (250, 40), (265, 40), (275, 105), # Middle
        (300, 115), (310, 70), (325, 70), (335, 130), # Index
        (350, 210), (390, 250), (395, 275), (350, 300), # Thumb
        (310, 350), (280, 375), (200, 380)
    ]
    draw.polygon(hand_poly, fill=(13, 7, 32, 255), outline=(124, 58, 237, 255), width=2)
    
    # Draw glowing lines
    # Life line
    draw.line([(200, 320), (220, 260), (250, 200), (290, 160)], fill=(124, 58, 237, 220), width=4)
    # Head line
    draw.line([(140, 220), (200, 210), (270, 180)], fill=(245, 158, 11, 220), width=4)
    # Heart line
    draw.line([(130, 160), (210, 170), (300, 150)], fill=(129, 140, 248, 220), width=4)
    # Fate line
    draw.line([(200, 360), (210, 270), (215, 160)], fill=(34, 211, 238, 220), width=4)

    # Convert edited image to base64
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    img_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return {
        "score": score,
        "personality": p_index,
        "wealth": w_index,
        "love": l_meter,
        "health": health,
        "image": f"data:image/jpeg;base64,{img_b64}"
    }

@app.post("/api/compatibility")
def check_compatibility(req: CompatibilityRequest):
    try:
        date1 = datetime.strptime(req.dob1, "%Y-%m-%d").date()
        date2 = datetime.strptime(req.dob2, "%Y-%m-%d").date()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date format.")

    longs1 = calculate_geocentric_longitudes(date1)
    longs2 = calculate_geocentric_longitudes(date2)
    nums1 = calculate_numerology(req.name1, req.dob1)
    nums2 = calculate_numerology(req.name2, req.dob2)

    # Calculate communication (Mercury)
    m1 = longs1["Mercury"]
    m2 = longs2["Mercury"]
    comm_score = int(100 - (abs(m1 - m2) % 180) / 1.8)

    # Calculate love (Venus/Moon)
    v1 = longs1["Venus"]
    v2 = longs2["Venus"]
    love_score = int(100 - (abs(v1 - v2) % 180) / 1.8)

    # Calculate trust (Saturn)
    s1 = longs1["Saturn"]
    s2 = longs2["Saturn"]
    trust_score = int(100 - (abs(s1 - s2) % 180) / 1.8)

    # Calculate career (Jupiter/Sun)
    j1 = longs1["Jupiter"]
    j2 = longs2["Jupiter"]
    career_score = int(100 - (abs(j1 - j2) % 180) / 1.8)

    # Combine with life path numbers
    lp1 = nums1["life_path"]
    lp2 = nums2["life_path"]
    lp_diff = abs(lp1 - lp2)
    lp_factor = 100 - (lp_diff * 10)
    
    overall = int((comm_score + love_score + trust_score + career_score + lp_factor) / 5)
    overall = max(40, min(99, overall)) # Bound between 40 and 99

    # Generate custom analysis description
    signs1 = ZODIAC_SIGNS[int(longs1["Sun"] // 30)]
    signs2 = ZODIAC_SIGNS[int(longs2["Sun"] // 30)]
    
    desc = (
        f"The connection between {req.name1} ({signs1}) and {req.name2} ({signs2}) resonates at {overall}% compatibility. "
        f"Your Venus alignment registers a love score of {love_score}%, signaling strong emotional resonance. "
        f"Communication matches at {comm_score}%, suggesting intellectual alignment. "
        f"Together, your Life Paths ({lp1} & {lp2}) indicate a destiny built on cooperative growth."
    )

    return {
        "overall": overall,
        "love": love_score,
        "communication": comm_score,
        "trust": trust_score,
        "career": career_score,
        "description": desc
    }

@app.post("/api/chat")
async def chat_oracle(req: ChatRequest):
    # Retrieve computed variables to inject context
    try:
        birth_date = datetime.strptime(req.dob, "%Y-%m-%d").date()
    except Exception:
        birth_date = date.today()
        
    longitudes = calculate_geocentric_longitudes(birth_date)
    nums = calculate_numerology(req.name, req.dob)
    
    # Identify zodiac signs
    sun_sign = ZODIAC_SIGNS[int(longitudes["Sun"] // 30)]
    moon_sign = ZODIAC_SIGNS[int(longitudes["Moon"] // 30)]
    
    system_prompt = (
        f"You are Destiny Oracle, a premium Vedic AI astrologer. The user's details are:\n"
        f"- Name: {req.name}\n"
        f"- Date of Birth: {req.dob} at {req.tob} (Place: {req.pob})\n"
        f"- Life Path Number: {nums['life_path']} ({nums['life_path_desc']})\n"
        f"- Sun Sign: {sun_sign}\n"
        f"- Moon Sign: {moon_sign}\n"
        f"Generate a personalized, mystic response. User asks: {req.message}"
    )

    api_key = os.environ.get("GEMINI_API_KEY")
    
    # ── FALLBACK ENGINE (LOCAL DYNAMIC MYSTIC RESPONSE) ─────────────────
    def fallback_generator():
        q = req.message.lower()
        if "career" in q or "job" in q or "work" in q or "business" in q:
            response = (
                f"Greetings {req.name}. I have consulted your cosmic blueprint. With your Sun shining in "
                f"{sun_sign} and your Life Path number {nums['life_path']}, your career is entering a phase of "
                f"substantial action. The transit of Jupiter aligns favorably, highlighting your native leadership. "
                f"Be patient as Saturn's retrograde signals building work; by mid-August, paths will open."
            )
        elif "love" in q or "marriage" in q or "relationship" in q or "compatibility" in q:
            response = (
                f"Namaste {req.name}. The planetary lines show Venus alignment in a trine aspect to your Moon in "
                f"{moon_sign}. This cosmic positioning brings deep harmony, resolving previous friction. Cultivate "
                f"expression in your heart chakra to align fully with this incoming cycle."
            )
        elif "money" in q or "wealth" in q or "finance" in q or "rich" in q:
            response = (
                f"Welcome, {req.name}. Jupiter's presence in your financial sectors promises expansion, but retrograde "
                f"currents advise caution. Avoid impulsive investments until the lunar eclipse settles. Your Life Path "
                f"{nums['life_path']} urges you to ground your financial decisions in practical foundation."
            )
        elif "health" in q or "life" in q or "energy" in q:
            response = (
                f"Hello {req.name}. Your Ascendant lord is currently traversing sensitive segments, indicating a minor "
                f"dip in your life force (Prana). Focus on grounding practices. Stand barefoot on Earth and slow "
                f"your breath. Your energy levels will return to high metrics as Mars transitions."
            )
        else:
            response = (
                f"Greetings {req.name}, seeker of cosmic truth. Your birth charts reveal that you are in a cycle of "
                f"self-discovery. With your Moon in {moon_sign} and Sun in {sun_sign}, you balance deep emotional depth "
                f"with strong outward purpose. Meditate on your core Life Path {nums['life_path']} to navigate your "
                f"current transitions."
            )
            
        # Stream character-by-character to simulate SSE typewriter streaming
        for i in range(0, len(response), 4):
            chunk = response[i:i+4]
            yield f"data: {json.dumps({'text': chunk})}\n\n"
            time.sleep(0.015)
        yield "data: [DONE]\n\n"

    # ── GEMINI API CONNECTION (IF API KEY AVAILABLE) ────────────────────
    if api_key:
        def gemini_generator():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            headers = {"Content-Type": "application/json"}
            
            # Format chat history to Gemini formats
            contents_list = []
            for h in req.history:
                role = "user" if h.get("sender") == "user" else "model"
                contents_list.append({
                    "role": role,
                    "parts": [{"text": h.get("text", "")}]
                })
            
            # Inject system context
            contents_list.insert(0, {
                "role": "user",
                "parts": [{"text": f"[System Context: {system_prompt}]"}]
            })
            contents_list.append({
                "role": "user",
                "parts": [{"text": req.message}]
            })
            
            body = {"contents": contents_list}
            req_data = json.dumps(body).encode("utf-8")
            
            try:
                urllib_req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
                with urllib.request.urlopen(urllib_req) as response:
                    res_body = response.read().decode("utf-8")
                    res_json = json.loads(res_body)
                    res_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                    
                    # Stream the response chunk-by-chunk to the client
                    for i in range(0, len(res_text), 4):
                        yield f"data: {json.dumps({'text': res_text[i:i+4]})}\n\n"
                        time.sleep(0.01)
                    yield "data: [DONE]\n\n"
            except Exception as e:
                # Fallback to local script if request fails
                for chunk in fallback_generator():
                    yield chunk
        
        return StreamingResponse(gemini_generator(), media_type="text/event-stream")
    else:
        return StreamingResponse(fallback_generator(), media_type="text/event-stream")


# ── 6. PDF COSMIC BLUEPRINT COMPILER (REPORTLAB) ─────────────────────

class NumberedCanvas(canvas.Canvas):
    # Canvas helper drawing headers and page numbers
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        
        # Don't draw decoration on Cover Page (Page 1)
        if self._pageNumber > 1:
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#9D8FBF"))
            
            # Header
            self.drawString(54, 750, "DESTINY X — COSMIC COMPENDIUM REPORT")
            self.setStrokeColor(colors.HexColor("#2E1F5E"))
            self.setLineWidth(0.5)
            self.line(54, 742, 558, 742)
            
            # Footer
            self.line(54, 55, 558, 55)
            self.drawString(54, 42, "CONFIDENTIAL · PERSONAL COSMIC BLUEPRINT")
            self.drawRightString(558, 42, f"Page {self._pageNumber} of {page_count}")
            
        self.restoreState()

@app.get("/api/pdf-report")
def generate_pdf_report(name: str = "Seeker", dob: str = "2000-01-01", tob: str = "12:00", pob: str = "Earth"):
    # Run core calculations
    try:
        birth_date = datetime.strptime(dob, "%Y-%m-%d").date()
    except Exception:
        birth_date = date.today()
        
    longitudes = calculate_geocentric_longitudes(birth_date)
    nums = calculate_numerology(name, dob)
    sun_sign = ZODIAC_SIGNS[int(longitudes["Sun"] // 30)]
    moon_sign = ZODIAC_SIGNS[int(longitudes["Moon"] // 30)]

    pdf_buffer = io.BytesIO()
    
    # Document styling settings
    # Setup margins for header and footer spacing
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=80,
        bottomMargin=80
    )
    
    styles = getSampleStyleSheet()
    
    # Modify default styles for a luxury celestial aesthetic
    title_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=32,
        textColor=colors.HexColor("#F59E0B"),
        leading=38,
        alignment=1, # Center
        spaceAfter=15
    )
    
    subtitle_style = ParagraphStyle(
        "CoverSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=14,
        textColor=colors.HexColor("#E2E0FF"),
        leading=18,
        alignment=1,
        spaceAfter=30
    )
    
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#7C3AED"),
        leading=22,
        spaceBefore=15,
        spaceAfter=10,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10,
        textColor=colors.HexColor("#110D2A"),
        leading=14,
        spaceAfter=8
    )

    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#110D2A"),
        leading=12
    )
    
    story = []

    # ── PAGE 1: COVER PAGE ──────────────────────────────────────────
    story.append(Spacer(1, 150))
    story.append(Paragraph("DESTINY X", title_style))
    story.append(Paragraph("✦ BEYOND THE HORIZON ✦", subtitle_style))
    story.append(Spacer(1, 40))
    
    meta_text = (
        f"<font color='#7C3AED'><b>Name:</b></font> {name}<br/>"
        f"<font color='#7C3AED'><b>Birth Details:</b></font> {dob} at {tob} ({pob})<br/>"
        f"<font color='#7C3AED'><b>Generated:</b></font> {datetime.now().strftime('%B %d, %Y')}<br/>"
    )
    story.append(Paragraph(meta_text, ParagraphStyle("CoverMeta", parent=body_style, fontSize=11, leading=16, alignment=1)))
    story.append(PageBreak())

    # ── PAGE 2: ASTROLOGY CHART ──────────────────────────────────────
    story.append(Paragraph("I. Astrological Blueprint & Grahas", heading_style))
    story.append(Paragraph(
        f"At the moment of your birth, the Eastern horizon was rising under the planetary alignment. "
        f"Your geocentric cosmic placements map your spiritual Sun in <b>{sun_sign}</b> and Moon in <b>{moon_sign}</b>. "
        f"This solar-lunar convergence governs your core drive and your emotional processing centers.",
        body_style
    ))
    story.append(Spacer(1, 10))
    
    # Table of planet positions
    table_data = [[
        Paragraph("<b>Planet</b>", cell_style),
        Paragraph("<b>Zodiac Sign</b>", cell_style),
        Paragraph("<b>Degree</b>", cell_style)
    ]]
    for planet, long_val in longitudes.items():
        sign_idx = int(long_val // 30)
        deg = long_val % 30
        deg_str = f"{int(deg)}° {int((deg - int(deg)) * 60)}'"
        table_data.append([
            Paragraph(planet, cell_style),
            Paragraph(ZODIAC_SIGNS[sign_idx], cell_style),
            Paragraph(deg_str, cell_style)
        ])
        
    t = Table(table_data, colWidths=[150, 150, 150])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#7C3AED")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E0FF")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F5F3FF")])
    ]))
    # Adjust header text color styling manually by setting it in ParagraphStyle or wrapping it
    story.append(t)
    story.append(PageBreak())

    # ── PAGE 3: NUMEROLOGY BLUEPRINT ─────────────────────────────────
    story.append(Paragraph("II. Numerological Matrices", heading_style))
    story.append(Paragraph(
        "Numerology maps the vibration of your name and birth date. Each number resonates with unique cosmic keys.",
        body_style
    ))
    story.append(Spacer(1, 10))
    
    num_table = [
        [Paragraph("<b>Dimension</b>", cell_style), Paragraph("<b>Pythagorean Grid</b>", cell_style), Paragraph("<b>Chaldean Grid</b>", cell_style)],
        [Paragraph("<b>Life Path Number</b>", cell_style), Paragraph(str(nums["life_path"]), cell_style), Paragraph(str(nums["life_path"]), cell_style)],
        [Paragraph("<b>Birthday Number</b>", cell_style), Paragraph(str(nums["birthday_number"]), cell_style), Paragraph(str(nums["birthday_number"]), cell_style)],
        [Paragraph("<b>Expression Number</b>", cell_style), Paragraph(str(nums["pythagorean"]["expression"]), cell_style), Paragraph(str(nums["chaldean"]["expression"]), cell_style)],
        [Paragraph("<b>Soul Urge (Vowels)</b>", cell_style), Paragraph(str(nums["pythagorean"]["soul_urge"]), cell_style), Paragraph(str(nums["chaldean"]["soul_urge"]), cell_style)],
        [Paragraph("<b>Personality</b>", cell_style), Paragraph(str(nums["pythagorean"]["personality"]), cell_style), Paragraph(str(nums["chaldean"]["personality"]), cell_style)]
    ]
    
    t_num = Table(num_table, colWidths=[180, 135, 135])
    t_num.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#4338CA")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E0FF")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F5F3FF")])
    ]))
    story.append(t_num)
    story.append(Spacer(1, 20))
    
    story.append(Paragraph(f"<b>Your Life Path Number is {nums['life_path']}:</b>", ParagraphStyle("LPHeader", parent=body_style, fontName="Helvetica-Bold")))
    story.append(Paragraph(nums["life_path_desc"], body_style))
    story.append(PageBreak())

    # ── PAGE 4: DETAILED EXPLANATION AND CLOSING ──────────────────────
    story.append(Paragraph("III. Cosmic Guidance & Destiny Blueprint", heading_style))
    story.append(Paragraph(
        f"Greetings Seeker {name}. Your full blueprint combines the fire of {sun_sign} and the mental depth of "
        f"{moon_sign} with the intellectual seekings of Life Path {nums['life_path']}. "
        f"You are built to pursue deep knowledge and integrate your findings into concrete structures.<br/><br/>"
        f"Use this book of wisdom to guide your decisions. Maintain connection with the elements, understand that retrograde cycles "
        f"are periods of introspection, and align your daily paths with the flow of the cosmos.",
        body_style
    ))
    
    # Compile document
    doc.build(story, canvasmaker=NumberedCanvas)
    
    pdf_buffer.seek(0)
    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=destiny_x_{name}_blueprint.pdf"}
    )


# Serve index.html static file
@app.get("/")
@app.get("/index.html")
def read_root():
    headers = {
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0"
    }
    return FileResponse("/Users/aryasharma/destinyX/index.html", headers=headers)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
