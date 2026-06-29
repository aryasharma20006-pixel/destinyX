import json
from datetime import datetime
from celestial_math import calculate_geocentric_longitudes, build_kundli_svg, ZODIAC_SIGNS

def handler(event, context):
    headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
        "Content-Type": "application/json"
    }
    
    if event.get("httpMethod") == "OPTIONS":
        return {"statusCode": 200, "headers": headers, "body": ""}
        
    try:
        body = json.loads(event.get("body", "{}"))
        dob = body.get("dob")
        tob = body.get("tob", "12:00")
        
        if not dob:
            return {"statusCode": 400, "headers": headers, "body": json.dumps({"detail": "Missing dob parameter"})}
            
        birth_date = datetime.strptime(dob, "%Y-%m-%d").date()
        longitudes = calculate_geocentric_longitudes(birth_date)
        svg_chart = build_kundli_svg(longitudes, tob)
        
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
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({
                "svg": svg_chart,
                "planets": planets_data
            })
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"detail": str(e)})
        }
