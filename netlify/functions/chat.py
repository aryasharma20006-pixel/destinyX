import json
import os
import urllib.request
import urllib.error
from datetime import datetime, date
from celestial_math import calculate_geocentric_longitudes, calculate_numerology, ZODIAC_SIGNS

def handler(event, context):
    headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
        "Content-Type": "text/event-stream"
    }
    
    if event.get("httpMethod") == "OPTIONS":
        return {"statusCode": 200, "headers": headers, "body": ""}
        
    try:
        body = json.loads(event.get("body", "{}"))
        message = body.get("message", "")
        name = body.get("name", "Seeker")
        dob = body.get("dob", "2000-01-01")
        tob = body.get("tob", "12:00")
        pob = body.get("pob", "Earth")
        history = body.get("history", [])

        try:
            birth_date = datetime.strptime(dob, "%Y-%m-%d").date()
        except Exception:
            birth_date = date.today()
            
        longitudes = calculate_geocentric_longitudes(birth_date)
        nums = calculate_numerology(name, dob)
        
        sun_sign = ZODIAC_SIGNS[int(longitudes["Sun"] // 30)]
        moon_sign = ZODIAC_SIGNS[int(longitudes["Moon"] // 30)]
        
        system_prompt = (
            f"You are Destiny Oracle, a premium Vedic AI astrologer. The user's details are:\n"
            f"- Name: {name}\n"
            f"- Date of Birth: {dob} at {tob} (Place: {pob})\n"
            f"- Life Path Number: {nums['life_path']} ({nums['life_path_desc']})\n"
            f"- Sun Sign: {sun_sign}\n"
            f"- Moon Sign: {moon_sign}\n"
            f"Generate a personalized, mystic response. User asks: {message}"
        )

        api_key = os.environ.get("GEMINI_API_KEY")
        response_text = ""
        
        if api_key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            req_headers = {"Content-Type": "application/json"}
            
            contents_list = []
            for h in history:
                role = "user" if h.get("sender") == "user" else "model"
                contents_list.append({
                    "role": role,
                    "parts": [{"text": h.get("text", "")}]
                })
            
            contents_list.insert(0, {
                "role": "user",
                "parts": [{"text": f"[System Context: {system_prompt}]"}]
            })
            contents_list.append({
                "role": "user",
                "parts": [{"text": message}]
            })
            
            req_body = json.dumps({"contents": contents_list}).encode("utf-8")
            try:
                urllib_req = urllib.request.Request(url, data=req_body, headers=req_headers, method="POST")
                with urllib.request.urlopen(urllib_req) as response:
                    res_body = response.read().decode("utf-8")
                    res_json = json.loads(res_body)
                    response_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:
                response_text = ""

        if not response_text:
            q = message.lower()
            if "career" in q or "job" in q or "work" in q or "business" in q:
                response_text = (
                    f"Greetings {name}. I have consulted your cosmic blueprint. With your Sun shining in "
                    f"{sun_sign} and your Life Path number {nums['life_path']}, your career is entering a phase of "
                    f"substantial action. The transit of Jupiter aligns favorably, highlighting your native leadership. "
                    f"Be patient as Saturn's retrograde signals building work; by mid-August, paths will open."
                )
            elif "love" in q or "marriage" in q or "relationship" in q or "compatibility" in q:
                response_text = (
                    f"Namaste {name}. The planetary lines show Venus alignment in a trine aspect to your Moon in "
                    f"{moon_sign}. This cosmic positioning brings deep harmony, resolving previous friction. Cultivate "
                    f"expression in your heart chakra to align fully with this incoming cycle."
                )
            elif "money" in q or "wealth" in q or "finance" in q or "rich" in q:
                response_text = (
                    f"Welcome, {name}. Jupiter's presence in your financial sectors promises expansion, but retrograde "
                    f"currents advise caution. Avoid impulsive investments until the lunar eclipse settles. Your Life Path "
                    f"{nums['life_path']} urges you to ground your financial decisions in practical foundation."
                )
            elif "health" in q or "life" in q or "energy" in q:
                response_text = (
                    f"Hello {name}. Your Ascendant lord is currently traversing sensitive segments, indicating a minor "
                    f"dip in your life force (Prana). Focus on grounding practices. Stand barefoot on Earth and slow "
                    f"your breath. Your energy levels will return to high metrics as Mars transitions."
                )
            else:
                response_text = (
                    f"Greetings {name}, seeker of cosmic truth. Your birth charts reveal that you are in a cycle of "
                    f"self-discovery. With your Moon in {moon_sign} and Sun in {sun_sign}, you balance deep emotional depth "
                    f"with strong outward purpose. Meditate on your core Life Path {nums['life_path']} to navigate your "
                    f"current transitions."
                )

        sse_lines = []
        for i in range(0, len(response_text), 4):
            chunk = response_text[i:i+4]
            sse_lines.append(f"data: {json.dumps({'text': chunk})}")
        sse_lines.append("data: [DONE]")
        
        body_content = "\n".join(sse_lines) + "\n"

        return {
            "statusCode": 200,
            "headers": headers,
            "body": body_content
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": headers,
            "body": f"data: {json.dumps({'text': 'Error: ' + str(e)})}\ndata: [DONE]\n"
        }
