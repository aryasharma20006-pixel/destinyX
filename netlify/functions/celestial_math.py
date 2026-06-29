import io
import math
import base64
from datetime import datetime, date
from typing import Dict
from PIL import Image, ImageDraw, ImageFont

# ── 1. MATHEMATICAL ASTROLOGY RESOLVER (GEOCENTRIC KEPLERIAN) ────────
ORBITAL_ELEMENTS = {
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
    m_rad = math.radians(m % 360.0)
    e_curr = m_rad
    for _ in range(10):
        delta = e_curr - e * math.sin(e_curr) - m_rad
        e_curr = e_curr - delta / (1.0 - e * math.cos(e_curr))
    return math.degrees(e_curr)

def get_heliocentric_vector(planet_name: str, centuries: float) -> tuple:
    elements = ORBITAL_ELEMENTS[planet_name]
    a = elements["a"][0] + elements["a"][1] * centuries
    e = elements["e"][0] + elements["e"][1] * centuries
    I = elements["I"][0] + elements["I"][1] * centuries
    L = elements["L"][0] + elements["L"][1] * centuries
    varpi = elements["varpi"][0] + elements["varpi"][1] * centuries
    Omega = elements["Omega"][0] + elements["Omega"][1] * centuries
    
    omega = varpi - Omega
    M = L - varpi
    
    E = solve_kepler(M, e)
    E_rad = math.radians(E)
    
    x_orb = a * (math.cos(E_rad) - e)
    y_orb = a * math.sqrt(1.0 - e*e) * math.sin(E_rad)
    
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
    ref_jd = 2451545.0
    y, m, d = birth_date.year, birth_date.month, birth_date.day
    if m <= 2:
        y -= 1
        m += 12
    A = math.floor(y / 100)
    B = 2 - A + math.floor(A / 4)
    jd = math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + B - 1524.5
    
    days_since_j2000 = jd - ref_jd
    centuries = days_since_j2000 / 36525.0
    
    ex, ey, ez = get_heliocentric_vector("Sun", centuries)
    ex, ey, ez = -ex, -ey, -ez
    
    longitudes = {}
    longitudes["Sun"] = (math.degrees(math.atan2(-ex, -ey)) + 90.0) % 360.0
    
    for planet in ["Mercury", "Venus", "Mars", "Jupiter", "Saturn"]:
        px, py, pz = get_heliocentric_vector(planet, centuries)
        gx = px - ex
        gy = py - ey
        long = math.degrees(math.atan2(gy, gx))
        longitudes[planet] = long % 360.0
        
    l0 = (218.316 + 13.176396 * days_since_j2000) % 360.0
    mm = (134.963 + 13.064993 * days_since_j2000) % 360.0
    ms = (357.529 + 0.985600 * days_since_j2000) % 360.0
    d_elong = (297.850 + 12.190749 * days_since_j2000) % 360.0
    
    evection = 1.274 * math.sin(math.radians(2*d_elong - mm))
    variation = 0.658 * math.sin(math.radians(2*d_elong))
    annual_eq = -0.186 * math.sin(math.radians(ms))
    moon_long = l0 + evection + variation + annual_eq
    longitudes["Moon"] = moon_long % 360.0
    
    rahu = (125.0445 - 0.05295376 * days_since_j2000) % 360.0
    longitudes["Rahu"] = rahu
    longitudes["Ketu"] = (rahu + 180.0) % 360.0
    
    return longitudes

def build_kundli_svg(longitudes: Dict[str, float], birth_time_str: str) -> str:
    try:
        t_parts = birth_time_str.split(":")
        birth_hour = float(t_parts[0]) + float(t_parts[1]) / 60.0
    except Exception:
        birth_hour = 12.0
        
    hours_since_sunrise = (birth_hour - 6.0) % 24.0
    sun_long = longitudes["Sun"]
    sun_sign_idx = int(sun_long // 30)
    ascendant_idx = int((sun_sign_idx + (hours_since_sunrise * 0.5)) % 12)
    
    houses_planets = {i: [] for i in range(1, 13)}
    houses_signs = {}
    
    for i in range(1, 13):
        sign_idx = (ascendant_idx + i - 1) % 12
        houses_signs[i] = sign_idx + 1
        for planet, long_val in longitudes.items():
            p_sign_idx = int(long_val // 30)
            if p_sign_idx == sign_idx:
                houses_planets[i].append(PLANET_ABBRS[planet])
 
    house_positions = {
        1:  {"x": 200, "y": 140, "sx": 200, "sy": 170},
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
 
    svg_elements = []
    svg_elements.append('<rect x="0" y="0" width="400" height="400" fill="#110D2A" stroke="#2E1F5E" stroke-width="3"/>')
    svg_elements.append('<line x1="0" y1="0" x2="400" y2="400" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="0" y1="400" x2="400" y2="0" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="200" y1="0" x2="0" y2="200" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="0" y1="200" x2="200" y2="400" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="200" y1="400" x2="400" y2="200" stroke="#2E1F5E" stroke-width="2"/>')
    svg_elements.append('<line x1="400" y1="200" x2="200" y2="0" stroke="#2E1F5E" stroke-width="2"/>')
 
    for h, pos in house_positions.items():
        sign_num = houses_signs[h]
        svg_elements.append(f'<text x="{pos["sx"]}" y="{pos["sy"]}" fill="#F59E0B" font-size="12" font-family="sans-serif" text-anchor="middle" font-weight="600">{sign_num}</text>')
        planets = houses_planets[h]
        if planets:
            p_text = " ".join(planets)
            svg_elements.append(f'<text x="{pos["x"]}" y="{pos["y"]}" fill="#E2E0FF" font-size="14" font-family="sans-serif" text-anchor="middle" font-weight="700">{p_text}</text>')
 
    return f'<svg width="100%" height="100%" viewBox="0 0 400 400" xmlns="http://www.w3.org/2000/svg" style="background:#110D2A; border-radius:12px;">{"".join(svg_elements)}</svg>'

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
    dob_digits = [int(char) for char in dob_str if char.isdigit()]
    dob_sum = sum(dob_digits)
    life_path = reduce_number(dob_sum, keep_master=True)
    
    try:
        birth_day = int(dob_str.split("-")[2])
    except Exception:
        birth_day = 1
    birth_day_reduced = reduce_number(birth_day, keep_master=True)
    
    clean_name = "".join(c for c in name.upper() if c.isalpha())
    pyth_sum = sum(PYTHAGOREAN_GRID.get(char, 0) for char in clean_name)
    chald_sum = sum(CHALDEAN_GRID.get(char, 0) for char in clean_name)
    
    expression_p = reduce_number(pyth_sum, keep_master=True)
    expression_c = reduce_number(chald_sum, keep_master=True)
    
    vowels = "AEIOU"
    vowel_chars = [c for c in clean_name if c in vowels]
    consonant_chars = [c for c in clean_name if c not in vowels]
    
    soul_p = reduce_number(sum(PYTHAGOREAN_GRID.get(c, 0) for c in vowel_chars), keep_master=True)
    soul_c = reduce_number(sum(CHALDEAN_GRID.get(c, 0) for c in vowel_chars), keep_master=True)
    
    pers_p = reduce_number(sum(PYTHAGOREAN_GRID.get(c, 0) for c in consonant_chars), keep_master=True)
    pers_c = reduce_number(sum(CHALDEAN_GRID.get(c, 0) for c in consonant_chars), keep_master=True)
    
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
    img = Image.open(io.BytesIO(image_bytes))
    img = img.convert("RGB")
    width, height = img.size
    draw = ImageDraw.Draw(img, "RGBA")
    
    cx, cy = width // 2, height // 2
    r_core = min(width, height) // 4
    
    draw.ellipse([cx - r_core, cy - r_core, cx + r_core, cy + r_core], outline=(34, 211, 238, 220), width=3)
    draw.ellipse([cx - r_core - 20, cy - r_core - 20, cx + r_core + 20, cy + r_core + 20], outline=(124, 58, 237, 100), width=1)
    
    draw.line([cx - r_core - 40, cy, cx + r_core + 40, cy], fill=(34, 211, 238, 120), width=2)
    draw.line([cx, cy - r_core - 40, cx, cy + r_core + 40], fill=(34, 211, 238, 120), width=2)
    
    life_points = [(cx - 40, cy - 30), (cx - 20, cy + 20), (cx + 10, cy + 80), (cx + 50, cy + 120)]
    heart_points = [(cx - 80, cy - 60), (cx - 10, cy - 50), (cx + 60, cy - 30)]
    head_points = [(cx - 60, cy - 20), (cx + 10, cy - 10), (cx + 80, cy + 20)]
    fate_points = [(cx + 10, cy + 140), (cx, cy + 40), (cx - 10, cy - 40)]
    
    for line, color in [(life_points, (124, 58, 237, 220)), 
                        (heart_points, (129, 140, 248, 220)), 
                        (head_points, (245, 158, 11, 220)), 
                        (fate_points, (34, 211, 238, 220))]:
        for i in range(len(line) - 1):
            draw.line([line[i], line[i+1]], fill=color, width=4)
            draw.line([line[i], line[i+1]], fill=(color[0], color[1], color[2], 80), width=8)

    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
        
    draw.text((cx - r_core + 10, cy - r_core - 15), "BIOMETRIC PALM RAG V1.0", fill=(34, 211, 238, 255), font=font)
    draw.text((cx - 80, cy - 80), "HEART LINE", fill=(129, 140, 248, 255), font=font)
    draw.text((cx - 90, cy - 5), "HEAD LINE", fill=(245, 158, 11, 255), font=font)
    draw.text((cx - 5, cy + 100), "LIFE LINE", fill=(124, 58, 237, 255), font=font)

    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    img_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    
    return img_b64
