#!/usr/bin/env python3
"""
Download county-level employment data from BLS QCEW from 1990 to present.

This script downloads quarterly employment and wages data from the Bureau of Labor
Statistics' Quarterly Census of Employment and Wages (QCEW) program.

Data source: https://www.bls.gov/cew/
Data coverage: All US counties from 1990 to present

The script will:
1. Download annual single-file CSVs from BLS for each year
2. Extract and process the data
3. Filter to county-level total employment records
4. Save consolidated data by year and a master file
"""

import requests
import pandas as pd
import zipfile
import io
import time
from pathlib import Path
from datetime import datetime
import sys

# Configuration
START_YEAR = 1990
CURRENT_YEAR = datetime.now().year
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "employment"
RAW_DIR = OUTPUT_DIR / "raw"
PROCESSED_DIR = OUTPUT_DIR / "processed"

# BLS QCEW download URL pattern
BLS_URL_TEMPLATE = "https://data.bls.gov/cew/data/files/{year}/csv/{year}_annual_singlefile.zip"

# User agent to avoid blocking
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
}


def download_year(year, max_retries=3):
    """
    Download QCEW data for a specific year.

    Args:
        year: Year to download (1990-present)
        max_retries: Maximum number of download attempts

    Returns:
        Path to downloaded file, or None if download failed
    """
    url = BLS_URL_TEMPLATE.format(year=year)
    output_file = RAW_DIR / f"{year}_annual_singlefile.zip"

    # Skip if already downloaded
    if output_file.exists() and output_file.stat().st_size > 1000:
        print(f"  ✓ Already downloaded: {output_file.name}")
        return output_file

    print(f"  Downloading {year} from BLS...")

    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers=HEADERS, timeout=300, stream=True)

            if response.status_code == 200:
                # Check if we got actual data (not an error page)
                content = response.content
                if len(content) < 1000:  # Error pages are small
                    content_str = content.decode('utf-8', errors='ignore')
                    if 'denied' in content_str.lower() or 'forbidden' in content_str.lower():
                        raise Exception(f"Access denied by server: {content_str[:200]}")

                # Save the file
                with open(output_file, 'wb') as f:
                    f.write(content)

                file_size_mb = len(content) / (1024 * 1024)
                print(f"  ✓ Downloaded: {output_file.name} ({file_size_mb:.1f} MB)")
                return output_file

            elif response.status_code == 404:
                print(f"  ✗ Year {year} not available (404)")
                return None
            else:
                raise Exception(f"HTTP {response.status_code}: {response.text[:200]}")

        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                print(f"  ⚠ Attempt {attempt + 1} failed: {e}")
                print(f"  ⏳ Waiting {wait_time}s before retry...")
                time.sleep(wait_time)
            else:
                print(f"  ✗ Failed after {max_retries} attempts: {e}")
                return None

    return None


def process_year(year):
    """
    Process downloaded QCEW data for a specific year.

    Extracts county-level total employment data from the annual single file.

    Args:
        year: Year to process

    Returns:
        DataFrame with county employment data, or None if processing failed
    """
    zip_file = RAW_DIR / f"{year}_annual_singlefile.zip"

    if not zip_file.exists():
        print(f"  ✗ No data file found for {year}")
        return None

    print(f"  Processing {year}...")

    try:
        # Open and read the CSV from the zip file
        with zipfile.ZipFile(zip_file, 'r') as z:
            # The zip contains a single CSV file
            csv_filename = z.namelist()[0]
            print(f"    Reading {csv_filename}...")

            with z.open(csv_filename) as f:
                # Read CSV - QCEW files are large, so we'll read in chunks
                df = pd.read_csv(f, dtype=str, low_memory=False)

        print(f"    Loaded {len(df):,} total records")

        # Filter to county-level records
        # County records have area_fips codes that are 5 digits (state + county)
        # agglvl_code indicates the aggregation level
        # We want county-level (agglvl_code = 70) total employment (own_code = 0)

        df_county = df[
            (df['agglvl_code'] == '70') &  # County level
            (df['own_code'] == '0') &       # All ownerships (private + government)
            (df['industry_code'] == '10')   # Total, all industries
        ].copy()

        print(f"    Filtered to {len(df_county):,} county records")

        if len(df_county) == 0:
            print(f"    ⚠ No county records found for {year}")
            return None

        # Select and rename relevant columns
        columns_to_keep = {
            'area_fips': 'fips',
            'area_title': 'county_name',
            'year': 'year',
            'annual_avg_emplvl': 'employment',
            'total_annual_wages': 'total_wages',
            'annual_avg_estabs': 'establishments',
            'avg_annual_pay': 'avg_pay'
        }

        # Check which columns actually exist
        existing_cols = {k: v for k, v in columns_to_keep.items() if k in df_county.columns}
        df_county = df_county[list(existing_cols.keys())].rename(columns=existing_cols)

        # Convert numeric columns
        numeric_cols = ['employment', 'total_wages', 'establishments', 'avg_pay']
        for col in numeric_cols:
            if col in df_county.columns:
                df_county[col] = pd.to_numeric(df_county[col], errors='coerce')

        # Save processed data for this year
        output_file = PROCESSED_DIR / f"county_employment_{year}.csv"
        df_county.to_csv(output_file, index=False)
        print(f"  ✓ Saved: {output_file.name} ({len(df_county)} counties)")

        return df_county

    except Exception as e:
        print(f"  ✗ Error processing {year}: {e}")
        return None


def create_master_file(years):
    """
    Combine all yearly files into a master file.

    Args:
        years: List of years to combine
    """
    print("\nCreating master file...")

    all_data = []
    for year in years:
        file_path = PROCESSED_DIR / f"county_employment_{year}.csv"
        if file_path.exists():
            df = pd.read_csv(file_path)
            all_data.append(df)
            print(f"  ✓ Loaded {year}: {len(df)} counties")

    if not all_data:
        print("  ✗ No data files to combine")
        return

    # Combine all years
    df_master = pd.concat(all_data, ignore_index=True)

    # Sort by year and FIPS
    df_master = df_master.sort_values(['year', 'fips'])

    # Save master file
    master_file = PROCESSED_DIR / "county_employment_1990_present.csv"
    df_master.to_csv(master_file, index=False)

    # Create summary
    print(f"\n✓ Master file created: {master_file.name}")
    print(f"  Total records: {len(df_master):,}")
    print(f"  Years: {df_master['year'].min()} - {df_master['year'].max()}")
    print(f"  Unique counties: {df_master['fips'].nunique():,}")

    # Show summary statistics
    print(f"\n  Employment summary:")
    print(f"    Total: {df_master['employment'].sum():,.0f}")
    print(f"    Mean: {df_master['employment'].mean():,.0f}")
    print(f"    Median: {df_master['employment'].median():,.0f}")


def main():
    """Main download and processing function."""
    print("=" * 70)
    print("County Employment Data Download (BLS QCEW)")
    print("=" * 70)
    print(f"\nDownloading data from {START_YEAR} to {CURRENT_YEAR}")
    print(f"Output directory: {OUTPUT_DIR}\n")

    # Create directories
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # Download and process each year
    years_to_process = range(START_YEAR, CURRENT_YEAR + 1)
    successful_years = []

    print("Step 1: Downloading data from BLS...")
    print("-" * 70)
    for year in years_to_process:
        print(f"\nYear {year}:")
        result = download_year(year)
        if result:
            successful_years.append(year)
        time.sleep(1)  # Be polite to the server

    print(f"\n✓ Successfully downloaded {len(successful_years)} / {len(years_to_process)} years")

    # Process each downloaded year
    print("\n" + "=" * 70)
    print("Step 2: Processing data...")
    print("-" * 70)
    processed_years = []
    for year in successful_years:
        print(f"\nYear {year}:")
        result = process_year(year)
        if result is not None:
            processed_years.append(year)

    print(f"\n✓ Successfully processed {len(processed_years)} / {len(successful_years)} years")

    # Create master file
    if processed_years:
        print("\n" + "=" * 70)
        print("Step 3: Creating master file...")
        print("-" * 70)
        create_master_file(processed_years)

    # Final summary
    print("\n" + "=" * 70)
    print("Download Complete!")
    print("=" * 70)
    print(f"✓ Downloaded: {len(successful_years)} years")
    print(f"✓ Processed: {len(processed_years)} years")
    print(f"✓ Output directory: {OUTPUT_DIR}")

    if len(processed_years) < len(years_to_process):
        print(f"\n⚠ Note: {len(years_to_process) - len(processed_years)} years failed")
        print("  This may be due to data availability or network issues.")
        print("  Re-run this script to retry failed downloads.")

    return 0 if processed_years else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nDownload interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
