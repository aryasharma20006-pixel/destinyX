import json
from celestial_math import calculate_numerology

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
        name = body.get("name", "Seeker")
        dob = body.get("dob")
        
        if not dob:
            return {"statusCode": 400, "headers": headers, "body": json.dumps({"detail": "Missing dob parameter"})}
            
        data = calculate_numerology(name, dob)
        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps(data)
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"detail": str(e)})
        }
