#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import numpy as np
import json
from typing import Dict, List, Tuple, Set
from datetime import datetime

class ForecastDataExtractor:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.forecast_path = data_dir / "FAST-Forecast-2025-09-23.parquet"
        self.historical_path = data_dir / "violence_cm_updated.xlsx"
        self.covariate_path = data_dir / "cy_covariates.json"
        self.bluf_path = data_dir / "ptb_promptv2.json"
        
        self.forecast_data = None
        self.historical_data = None
        self.covariate_data = None
        self.bluf_lookup = None
        self.regional_countries = None
        
    def load_all_data(self):
        print("Loading forecast data...")
        self.forecast_data = pd.read_parquet(self.forecast_path)
        self.forecast_data['dates'] = pd.to_datetime(self.forecast_data['dates'])
        
        print("Loading historical data...")
        self.historical_data = pd.read_excel(self.historical_path)
        self.historical_data['total_fatalities'] = self.historical_data['ged_sb']
        
        print("Loading covariate data...")
        with open(self.covariate_path, 'r') as f:
            covariate_list = json.load(f)
        self.covariate_data = pd.DataFrame(covariate_list)
        
        print("Loading BLUF data...")
        with open(self.bluf_path, 'r', encoding='utf-8') as f:
            bluf_data = json.load(f)
        
        self.bluf_lookup = {}
        for result in bluf_data['results']:
            if result.get('success') and result.get('output'):
                key = (result['country_code'], result['month'], result['year'])
                self.bluf_lookup[key] = result['output'].strip()
        
        print("Filtering to MENA region...")
        regional_mask = (
            (self.historical_data['in_africa'] == 1) | 
            (self.historical_data['in_middle_east'] == 1)
        )
        self.regional_countries = set(self.historical_data[regional_mask]['isoab'].unique())
        
        self.forecast_data = self.forecast_data[
            self.forecast_data['isoab'].isin(self.regional_countries)
        ].copy()
        self.historical_data = self.historical_data[
            self.historical_data['isoab'].isin(self.regional_countries)
        ].copy()
        self.covariate_data = self.covariate_data[
            self.covariate_data['isoab.x'].isin(self.regional_countries)
        ].copy()
        
        print(f"Found {len(self.regional_countries)} MENA countries")
    
    def get_country_name(self, country_code: str) -> str:
        forecast_match = self.forecast_data[self.forecast_data['isoab'] == country_code]
        if not forecast_match.empty:
            return forecast_match['name'].iloc[0]
        
        historical_match = self.historical_data[self.historical_data['isoab'] == country_code]
        if not historical_match.empty:
            return historical_match['name'].iloc[0]
        
        return country_code
    
    def categorize_probability(self, prob: float) -> str:
        if prob <= 0.01:
            return "Near-certain no conflict"
        elif prob <= 0.50:
            return "Improbable conflict"
        elif prob <= 0.99:
            return "Probable conflict"
        else:
            return "Near-certain conflict"
    
    def categorize_intensity(self, predicted: float) -> str:
        if predicted == 0:
            return "0"
        elif predicted <= 10:
            return "1-10"
        elif predicted <= 100:
            return "11-100"
        elif predicted <= 1000:
            return "101-1,000"
        elif predicted <= 10000:
            return "1,001-10,000"
        else:
            return "10,001+"
    
    def get_historical_monthly_data(self, country_code: str) -> List[Dict]:
        country_historical = self.historical_data[
            self.historical_data['isoab'] == country_code
        ].copy()
        
        if country_historical.empty:
            return []
        
        monthly_data = []
        for year in range(2020, 2026):
            for month in range(1, 13):
                if year == 2025 and month >= 9:
                    continue
                
                year_month_data = country_historical[
                    (country_historical['Year'] == year) & 
                    (country_historical['Month'] == month)
                ]
                
                fatalities = 0
                if not year_month_data.empty:
                    fatalities = int(year_month_data['total_fatalities'].sum())
                
                monthly_data.append({
                    "date": f"{year}-{month:02d}",
                    "fatalities": fatalities
                })
        
        return monthly_data
    
    def calculate_historical_stats(self, country_code: str, target_month: int) -> Dict:
        country_historical = self.historical_data[
            self.historical_data['isoab'] == country_code
        ].copy()
        
        if country_historical.empty:
            return {"5yr_average": 0, "trend_slope": 0}
        
        target_month_values = []
        for year in range(2020, 2026):
            year_month_data = country_historical[
                (country_historical['Year'] == year) & 
                (country_historical['Month'] == target_month)
            ]
            if not year_month_data.empty:
                target_month_values.append(year_month_data['total_fatalities'].sum())
        
        avg = float(np.mean(target_month_values)) if target_month_values else 0
        
        slope = 0
        if len(target_month_values) >= 3:
            years = list(range(len(target_month_values)))
            slope = float(np.polyfit(years, target_month_values, 1)[0])
        
        return {
            "5yr_average": round(avg, 1),
            "trend_slope": round(slope, 1)
        }
    
    def get_covariate_percentiles(self, country_code: str) -> Dict:
        country_match = self.covariate_data[
            self.covariate_data['isoab.x'] == country_code
        ]
        
        if country_match.empty:
            return {}
        
        country_row = country_match.iloc[0]
        percentiles = {}
        
        covariate_cols = {
            'wdi_sp_dyn_imrt_in': 'infant_mortality',
            'vdem_v2x_ex_military': 'military_power'
        }
        
        for col, label in covariate_cols.items():
            if col in country_row and not pd.isna(country_row[col]):
                country_value = country_row[col]
                col_data = self.covariate_data[col].dropna()
                percentile = float((col_data <= country_value).mean() * 100)
                percentiles[label] = round(percentile, 0)
        
        return percentiles
    
    def get_monthly_distribution(self, month: int, year: int) -> pd.DataFrame:
        month_data = self.forecast_data[
            (self.forecast_data['dates'].dt.year == year) &
            (self.forecast_data['dates'].dt.month == month)
        ].copy()
        
        return month_data
    
    def get_cohort_countries(self, risk_category: str, intensity_category: str, 
                            month: int, year: int) -> List[Dict]:
        month_data = self.get_monthly_distribution(month, year)
        
        if month_data.empty:
            return []
        
        month_data['risk_category'] = month_data['outcome_p'].apply(self.categorize_probability)
        month_data['intensity_category'] = month_data['predicted'].apply(self.categorize_intensity)
        
        cohort_data = month_data[
            (month_data['risk_category'] == risk_category) & 
            (month_data['intensity_category'] == intensity_category)
        ].copy()
        
        cohort_data = cohort_data.sort_values('predicted', ascending=False)
        
        cohort_list = []
        for _, row in cohort_data.iterrows():
            cohort_list.append({
                "country_code": row['isoab'],
                "country_name": self.get_country_name(row['isoab']),
                "predicted_fatalities": float(row['predicted'])
            })
        
        return cohort_list
    
    def get_regional_distribution(self, month: int, year: int) -> List[Dict]:
        month_data = self.get_monthly_distribution(month, year)
        
        if month_data.empty:
            return []
        
        regional_list = []
        for _, row in month_data.iterrows():
            regional_list.append({
                "country_code": row['isoab'],
                "country_name": self.get_country_name(row['isoab']),
                "probability": float(row['outcome_p']),
                "predicted_fatalities": float(row['predicted'])
            })
        
        return regional_list
    
    def extract_forecast(self, country_code: str, month: int, year: int) -> Dict:
        month_data = self.get_monthly_distribution(month, year)
        target_country = month_data[month_data['isoab'] == country_code]
        
        if target_country.empty:
            return None
        
        target_row = target_country.iloc[0]
        
        probability = float(target_row['outcome_p'])
        predicted = float(target_row['predicted'])
        
        month_data['prob_category'] = month_data['outcome_p'].apply(self.categorize_probability)
        month_data['pred_category'] = month_data['predicted'].apply(self.categorize_intensity)
        
        prob_percentile = float((month_data['outcome_p'] <= probability).mean() * 100)
        pred_percentile = float((month_data['predicted'] <= predicted).mean() * 100)
        
        risk_category = self.categorize_probability(probability)
        intensity_category = self.categorize_intensity(predicted)
        
        bluf_key = (country_code, month, year)
        bluf_text = self.bluf_lookup.get(bluf_key, "")
        
        historical_monthly = self.get_historical_monthly_data(country_code)
        historical_stats = self.calculate_historical_stats(country_code, month)
        covariate_percentiles = self.get_covariate_percentiles(country_code)
        cohort = self.get_cohort_countries(risk_category, intensity_category, month, year)
        regional_dist = self.get_regional_distribution(month, year)
        
        forecast_dict = {
            "country_code": country_code,
            "country_name": self.get_country_name(country_code),
            "month": month,
            "year": year,
            "forecast": {
                "probability": round(probability, 3),
                "predicted_fatalities": round(predicted, 1),
                "probability_percentile": round(prob_percentile, 0),
                "fatalities_percentile": round(pred_percentile, 0),
                "risk_category": risk_category,
                "intensity_category": intensity_category
            },
            "historical": {
                "monthly_data": historical_monthly,
                "5yr_average": historical_stats["5yr_average"],
                "trend_slope": historical_stats["trend_slope"]
            },
            "covariates": covariate_percentiles,
            "bluf": bluf_text,
            "cohort": cohort,
            "regional_context": regional_dist
        }
        
        return forecast_dict
    
    def extract_all_forecasts(self) -> List[Dict]:
        month_mappings = {
            552: (12, 2025),
            555: (3, 2026),
            561: (9, 2026)
        }
        
        all_forecasts = []
        
        for outcome_n, (month, year) in month_mappings.items():
            month_data = self.forecast_data[self.forecast_data['outcome_n'] == outcome_n]
            
            print(f"Extracting {month}/{year} forecasts...")
            for _, row in month_data.iterrows():
                country_code = row['isoab']
                forecast = self.extract_forecast(country_code, month, year)
                if forecast:
                    all_forecasts.append(forecast)
        
        return all_forecasts

def main():
    # Source files live alongside this script (prep/); output goes to the
    # sibling data/ folder that the dashboard actually reads from.
    data_dir = Path(__file__).parent
    output_file = Path(__file__).parent.parent / "data" / "forecast_data.json"

    extractor = ForecastDataExtractor(data_dir)
    
    print("=" * 60)
    print("FORECAST DATA EXTRACTION")
    print("=" * 60)
    
    extractor.load_all_data()
    
    print("\nExtracting all forecasts...")
    all_forecasts = extractor.extract_all_forecasts()
    
    print(f"\nExtracted {len(all_forecasts)} total forecasts")
    
    output_data = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "total_forecasts": len(all_forecasts),
            "months": [
                {"month": 12, "year": 2025},
                {"month": 3, "year": 2026},
                {"month": 9, "year": 2026}
            ]
        },
        "forecasts": all_forecasts
    }
    
    print(f"\nWriting to {output_file}...")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    
    print("\n" + "=" * 60)
    print("EXTRACTION COMPLETE")
    print("=" * 60)
    print(f"Output: {output_file}")
    print(f"Total forecasts: {len(all_forecasts)}")

if __name__ == "__main__":
    main()