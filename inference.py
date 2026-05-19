import requests
import time
import random

EXPORTER_PREDICT_URL = "http://localhost:8001/predict"

COLUMNS = [
    "Pregnancies",
    "Glucose",
    "BloodPressure",
    "SkinThickness",
    "Insulin",
    "BMI",
    "DiabetesPedigreeFunction",
    "Age"
]

def make_row():
    return [
        random.randint(0, 15),            
        random.randint(70, 200),          
        random.randint(40, 120),          
        random.randint(0, 60),            
        random.randint(0, 300),           
        round(random.uniform(18, 50), 1), 
        round(random.uniform(0.05, 2.5), 3), 
        random.randint(18, 80)            
    ]

def main():
    headers = {"Content-Type": "application/json"}

    for i in range(40):
        payload = {
            "dataframe_split": {
                "columns": COLUMNS,
                "data": [make_row()]
            }
        }

        try:
            r = requests.post(EXPORTER_PREDICT_URL, json=payload, headers=headers, timeout=10)
            print(f"[{i}] status={r.status_code} resp={r.text[:120]}")
        except Exception as e:
            print(f"[{i}] error={e}")

        time.sleep(1)

if __name__ == "__main__":
    main()
