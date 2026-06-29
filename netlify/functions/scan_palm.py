import base64
import json
import re
from celestial_math import generate_palm_scan_overlay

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
        is_b64 = event.get("isBase64Encoded", False)
        raw_body = event.get("body", "")
        
        if is_b64:
            body_bytes = base64.b64decode(raw_body)
        else:
            body_bytes = raw_body.encode("utf-8") if isinstance(raw_body, str) else raw_body

        content_type = event.get("headers", {}).get("content-type") or event.get("headers", {}).get("Content-Type") or ""
        boundary_match = re.search(r"boundary=(.*)", content_type)
        
        if not boundary_match:
            return {"statusCode": 400, "headers": headers, "body": json.dumps({"detail": "Invalid multipart content type"})}
            
        boundary = boundary_match.group(1).encode("utf-8")
        parts = body_bytes.split(b"--" + boundary)
        
        image_bytes = None
        filename = "uploaded_palm.jpg"
        
        for part in parts:
            if b"Content-Disposition" in part:
                headers_part, content = part.split(b"\r\n\r\n", 1)
                if content.endswith(b"\r\n"):
                    content = content[:-2]
                if content.endswith(b"\r\n--"):
                    content = content[:-4]
                
                if b'name="file"' in headers_part or b'filename="' in headers_part:
                    image_bytes = content
                    fn_match = re.search(rb'filename="([^"]+)"', headers_part)
                    if fn_match:
                        filename = fn_match.group(1).decode("utf-8", errors="ignore")
                    break
        
        if not image_bytes:
            return {"statusCode": 400, "headers": headers, "body": json.dumps({"detail": "No file part found in request"})}
            
        processed_b64 = generate_palm_scan_overlay(image_bytes)
        
        score = 80 + int(hash(filename) % 18)
        p_index = 85 + int(hash(filename + "p") % 13)
        w_index = 70 + int(hash(filename + "w") % 26)
        l_meter = 75 + int(hash(filename + "l") % 23)
        health = 80 + int(hash(filename + "h") % 16)
        
        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({
                "score": score,
                "personality": p_index,
                "wealth": w_index,
                "love": l_meter,
                "health": health,
                "image": f"data:image/jpeg;base64,{processed_b64}"
            })
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"detail": str(e)})
        }
