
import pandas as pd
import json

def inspect():
    with open('resources/telemetry_data.json', 'r') as f:
        data = json.load(f)
    
    df = pd.json_normalize(data)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # 1. Check Last Record (Current Status)
    last_record = df.iloc[-1]
    print("\n--- LAST RECORD ---")
    print(f"Timestamp: {last_record['timestamp']}")
    print(f"Water Level: {last_record['metrics.water_level']}")
    
    # 2. Check Weekly Aggregation from Aug 19
    print("\n--- WEEKLY AGGREGATION (from Aug 19) ---")
    start_date = pd.Timestamp("2025-08-19").tz_localize('UTC') # Ensure timezone data matches if present
    
    # Filter data from start date
    mask = df['timestamp'] >= start_date
    filtered_df = df[mask].copy()
    
    if filtered_df.empty:
        print("No data found from Aug 19")
        return

    # Resample 7D from start date
    # Note: 'origin' requires pandas > 1.1.0
    try:
        weekly = filtered_df.resample('7D', on='timestamp', origin=start_date).agg({
            'metrics.water_level': 'mean',
            'metrics.bean_level': 'mean',
            'metrics.milk_level': 'mean',
            'metrics.temperature': 'mean',
            'metrics.pressure': 'mean',
            'metrics.cups_dispensed_today': 'mean' # Verify if this should be sum/max or mean
        })
        print(weekly)
        
        print("\n--- CALENDAR WEEK (W-MON) ---")
        weekly_mon = filtered_df.resample('W-MON', on='timestamp').mean(numeric_only=True)
        print(weekly_mon[['metrics.water_level', 'metrics.temperature']])
        
    except Exception as e:
        print(f"Resample failed: {e}")

if __name__ == "__main__":
    inspect()
