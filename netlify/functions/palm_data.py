import json
import base64
import io
from PIL import Image, ImageDraw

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
        query = event.get("queryStringParameters") or {}
        name = query.get("name", "Seeker")
        dob = query.get("dob", "2000-01-01")
        
        # Calculate deterministic metrics based on hash
        h_val = hash(name + dob)
        score = 80 + int(h_val % 18)
        p_index = 85 + int((h_val >> 1) % 13)
        w_index = 70 + int((h_val >> 2) % 26)
        l_meter = 75 + int((h_val >> 3) % 23)
        health = 80 + int((h_val >> 4) % 16)

        # Generate drawing
        img = Image.new("RGB", (400, 400), "#110D2A")
        draw = ImageDraw.Draw(img, "RGBA")
        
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
        
        draw.line([(200, 320), (220, 260), (250, 200), (290, 160)], fill=(124, 58, 237, 220), width=4)
        draw.line([(140, 220), (200, 210), (270, 180)], fill=(245, 158, 11, 220), width=4)
        draw.line([(130, 160), (210, 170), (300, 150)], fill=(129, 140, 248, 220), width=4)
        draw.line([(200, 360), (210, 270), (215, 160)], fill=(34, 211, 238, 220), width=4)

        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        img_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({
                "score": score,
                "personality": p_index,
                "wealth": w_index,
                "love": l_meter,
                "health": health,
                "image": f"data:image/jpeg;base64,{img_b64}"
            })
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"detail": str(e)})
        }
