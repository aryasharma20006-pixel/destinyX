import json
from datetime import datetime
from celestial_math import calculate_geocentric_longitudes, calculate_numerology, ZODIAC_SIGNS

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
        name1 = body.get("name1")
        dob1 = body.get("dob1")
        name2 = body.get("name2")
        dob2 = body.get("dob2")
        
        if not (name1 and dob1 and name2 and dob2):
            return {"statusCode": 400, "headers": headers, "body": json.dumps({"detail": "Missing required parameters"})}
            
        date1 = datetime.strptime(dob1, "%Y-%m-%d").date()
        date2 = datetime.strptime(dob2, "%Y-%m-%d").date()
        
        longs1 = calculate_geocentric_longitudes(date1)
        longs2 = calculate_geocentric_longitudes(date2)
        nums1 = calculate_numerology(name1, dob1)
        nums2 = calculate_numerology(name2, dob2)

        comm_score = int(100 - (abs(longs1["Mercury"] - longs2["Mercury"]) % 180) / 1.8)
        love_score = int(100 - (abs(longs1["Venus"] - longs2["Venus"]) % 180) / 1.8)
        trust_score = int(100 - (abs(longs1["Saturn"] - longs2["Saturn"]) % 180) / 1.8)
        career_score = int(100 - (abs(longs1["Jupiter"] - longs2["Jupiter"]) % 180) / 1.8)

        lp1 = nums1["life_path"]
        lp2 = nums2["life_path"]
        lp_diff = abs(lp1 - lp2)
        lp_factor = 100 - (lp_diff * 10)
        
        overall = int((comm_score + love_score + trust_score + career_score + lp_factor) / 5)
        overall = max(40, min(99, overall))

        signs1 = ZODIAC_SIGNS[int(longs1["Sun"] // 30)]
        signs2 = ZODIAC_SIGNS[int(longs2["Sun"] // 30)]
        
        desc = (
            f"The connection between {name1} ({signs1}) and {name2} ({signs2}) resonates at {overall}% compatibility. "
            f"Your Venus alignment registers a love score of {love_score}%, signaling strong emotional resonance. "
            f"Communication matches at {comm_score}%, suggesting intellectual alignment. "
            f"Together, your Life Paths ({lp1} & {lp2}) indicate a destiny built on cooperative growth."
        )

        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({
                "overall": overall,
                "love": love_score,
                "communication": comm_score,
                "trust": trust_score,
                "career": career_score,
                "description": desc
            })
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"detail": str(e)})
        }
