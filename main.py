# main_debug.py - DEBUG VERSION TO SEE WHAT POSTMAN IS SENDING
from fastapi import FastAPI, Request
from pydantic import BaseModel, model_validator
from typing import List, Optional, Union, Any
import json
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          
    allow_credentials=True,
    allow_methods=["*"],         
    allow_headers=["*"],         
)

items_storage: List[dict] = []

class Item(BaseModel):
    firstName: str
    lastName: str
    passportIssuedPlace: str
    passportNo: str
    visa_type: str
    applyingFrom: str
    dob: str
    gender: str
    occupation: str
    country_address: str
    country_number: Optional[str] = None
    email: str
    visa_option: str
    passportExpiryDate: str
    photoUrl: str
    visitReason: str
    hotel_address: str
    stayContactNo: str
    phone: str
    passportImgUrl: Optional[str] = None
    
    class Config:
        extra = "allow"
    
    @model_validator(mode='before')
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            normalized = data.copy()

            # -------------------------------
            # VISA TYPE / OPTION
            # -------------------------------
            if 'visa_type' not in normalized:
                normalized['visa_type'] = (
                    normalized.get('visa', {}).get('type')
                    or normalized.get('visa', {}).get('name')
                    or "NORMAL"
                )

            if 'visa_option' not in normalized:
                normalized['visa_option'] = (
                    normalized.get('visa', {}).get('name')
                    or "Tourist"
                )

            # -------------------------------
            # COUNTRY ADDRESS
            # -------------------------------
            if 'country_address' not in normalized:
                normalized['country_address'] = (
                    normalized.get('permanentAddress')
                    or normalized.get('stayAddress')
                    or "N/A"
                )

            # -------------------------------
            # HOTEL ADDRESS
            # -------------------------------
            if 'hotel_address' not in normalized:
                normalized['hotel_address'] = (
                    normalized.get('stayAddress')
                    or "N/A"
                )

            # -------------------------------
            # EXISTING NORMALIZATIONS (keep yours)
            # -------------------------------
            if 'passport_country' not in normalized and 'passportIssuedPlace' in normalized:
                normalized['passport_country'] = normalized['passportIssuedPlace']

            if 'passport_number' not in normalized and 'passportNo' in normalized:
                normalized['passport_number'] = normalized['passportNo']

            if 'country_number' not in normalized and 'phone' in normalized:
                normalized['country_number'] = normalized['phone']

            if 'passportExpiryDate' not in normalized and 'passport_validity' in normalized:
                normalized['passportExpiryDate'] = normalized['passport_validity']

            if 'photoUrl' not in normalized and 'user_image' in normalized:
                normalized['photoUrl'] = normalized['user_image']

            if 'passportImgUrl' not in normalized and 'passport_scan_url' in normalized:
                normalized['passportImgUrl'] = normalized['passport_scan_url']

            if 'stayContactNo' not in normalized and 'contact_number_nepal' in normalized:
                normalized['stayContactNo'] = normalized['contact_number_nepal']

            return normalized

        return data

    
    def to_normalized_dict(self) -> dict:
        return {
            "firstName": self.firstName,
            "lastName": self.lastName,
            "full_name": f"{self.firstName} {self.lastName}",
            "passport_country": self.passportIssuedPlace,
            "passport_number": self.passportNo,
            "visa_type": self.visa_type,
            "dob": self.dob,
            "gender": self.gender,
            "occupation": self.occupation,
            "country_address": self.country_address,
            "country_number": self.country_number or self.phone,
            "phone": self.phone,
            "email": self.email,
            "visa_option": self.visa_option,
            "passport_validity": self.passportExpiryDate,
            "passportExpiryDate": self.passportExpiryDate,
            "passport_scan_url": self.passportImgUrl,
            "passportImgUrl": self.passportImgUrl,
            "user_image": self.photoUrl,
            "photoUrl": self.photoUrl,
            "visitReason": self.visitReason,
            "hotel_address": self.hotel_address,
            "contact_number_nepal": self.stayContactNo,
            "stayContactNo": self.stayContactNo,
        }


class WrappedPayload(BaseModel):
    status: bool
    statusCode: int
    result: Item


@app.post("/bot-submissions")
async def add_mission_data(request: Request):
    """
    DEBUG VERSION - Shows exactly what Postman is sending
    """
    global items_storage
    
    # Get raw body first
    raw_body = await request.body()
    
    print("\n" + "🚀"*35)
    print("📨 RAW REQUEST RECEIVED FROM POSTMAN")
    print("🚀"*35)
    print("\n🔍 Raw Body:")
    print(raw_body.decode('utf-8'))
    print("\n" + "="*70)
    
    # Parse JSON
    try:
        body_json = await request.json()
        print("\n🔍 Parsed JSON:")
        print(json.dumps(body_json, indent=2))
        print("\n" + "="*70)
    except Exception as e:
        print(f"\n❌ JSON Parse Error: {e}")
        return {
            "status": False,
            "error": f"Invalid JSON: {str(e)}",
            "raw_body": raw_body.decode('utf-8')
        }
    
    # Try to validate
    try:
        # Check if it's wrapped payload
        if isinstance(body_json, dict) and 'status' in body_json and 'result' in body_json:
            print("\n✓ Detected: Wrapped Payload Format")
            payload = WrappedPayload(**body_json)
            items_storage.append(payload.result.to_normalized_dict())
        
        # Check if it's a list
        elif isinstance(body_json, list):
            print("\n✓ Detected: List Format")
            for item_data in body_json:
                item = Item(**item_data)
                items_storage.append(item.to_normalized_dict())
        
        # Single item
        else:
            print("\n✓ Detected: Single Item Format")
            item = Item(**body_json)
            items_storage.append(item.to_normalized_dict())
        
        print("\n" + "✅"*35)
        print("SUCCESS! Data stored successfully")
        print("✅"*35 + "\n")
        
        return {
            "status": True,
            "message": "Mission data automate start successfully",
            "queue_length": len(items_storage)
        }
        
    except Exception as e:
        print("\n" + "❌"*35)
        print("VALIDATION ERROR")
        print("❌"*35)
        print(f"\nError: {str(e)}")
        print("\nError Type:", type(e).__name__)
        
        import traceback
        print("\nFull Traceback:")
        traceback.print_exc()
        print("\n" + "="*70 + "\n")
        
        return {
            "status": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "received_data": body_json
        }


@app.get("/bot-submissions")
def get_mission_data():
    if not items_storage:
        return {
            "status": False,
            "result": None
        }

    return {
        "status": True,
        "result": items_storage[0]
    }


@app.get("/bot-submissions/next")
def get_next_mission():
    if not items_storage:
        return {
            "status": False,
            "result": None
        }

    return {
        "status": True,
        "result": items_storage.pop(0)
    }


@app.get("/bot-submissions/all")
def get_all_mission_data():
    return {
        "status": True,
        "count": len(items_storage),
        "data": items_storage
    }


@app.delete("/bot-submissions/clear")
def clear_all_mission_data():
    global items_storage
    count = len(items_storage)
    items_storage = []
    return {
        "status": True,
        "message": f"Cleared {count} application(s)"
    }