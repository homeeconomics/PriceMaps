# County Employment Data

This directory contains county-level employment data from the Bureau of Labor Statistics' Quarterly Census of Employment and Wages (QCEW) program.

## Data Source

- **Provider**: Bureau of Labor Statistics (BLS)
- **Program**: Quarterly Census of Employment and Wages (QCEW)
- **Coverage**: All US counties, 1990 to present
- **URL**: https://www.bls.gov/cew/

## Data Description

The QCEW program publishes a quarterly count of employment and wages reported by employers, covering more than 95 percent of U.S. jobs. The data includes:

- **Employment**: Annual average employment levels
- **Wages**: Total annual wages and average annual pay
- **Establishments**: Number of business establishments
- **Geography**: County-level (FIPS codes)
- **Industries**: Detailed NAICS industry breakdowns

## Downloading the Data

### Automated Download Script

Run the provided script to download all data from 1990 to present:

```bash
python3 scripts/download_county_employment.py
```

This script will:
1. Download annual single-file CSVs from BLS for each year (1990-present)
2. Extract and process the data to county-level records
3. Filter to total employment (all industries, all ownerships)
4. Save individual year files and a master file

### Output Files

After running the script, you'll find:

- `data/employment/raw/`: Downloaded ZIP files from BLS
- `data/employment/processed/`: Processed CSV files
  - `county_employment_YYYY.csv` - Individual year files
  - `county_employment_1990_present.csv` - Master file with all years

### Manual Download

If the automated script doesn't work (e.g., due to network restrictions), you can manually download the data:

1. Visit: https://www.bls.gov/cew/downloadable-data-files.htm
2. Download annual single-file CSVs for each year
3. Place ZIP files in `data/employment/raw/`
4. Run the processing step:
   ```python
   from scripts.download_county_employment import process_year, create_master_file

   # Process each year
   years = []
   for year in range(1990, 2026):
       if process_year(year):
           years.append(year)

   # Create master file
   create_master_file(years)
   ```

## Data Fields

The processed CSV files contain the following columns:

| Column | Description |
|--------|-------------|
| `fips` | 5-digit FIPS code (2-digit state + 3-digit county) |
| `county_name` | County name (e.g., "Los Angeles County, California") |
| `year` | Year of data |
| `employment` | Annual average employment level |
| `total_wages` | Total annual wages (in thousands of dollars) |
| `establishments` | Number of establishments |
| `avg_pay` | Average annual pay per worker |

## Usage Example

```python
import pandas as pd

# Load master file
df = pd.read_csv('data/employment/processed/county_employment_1990_present.csv')

# Filter to a specific county (e.g., Los Angeles County, CA)
la_county = df[df['fips'] == '06037']

# Plot employment over time
import matplotlib.pyplot as plt
plt.plot(la_county['year'], la_county['employment'])
plt.title('Los Angeles County Employment')
plt.xlabel('Year')
plt.ylabel('Employment')
plt.show()
```

## Data Notes

- **Industry Code**: Filtered to industry code "10" (Total, all industries)
- **Ownership**: Filtered to ownership code "0" (All ownerships: private + government)
- **Aggregation Level**: County level (agglvl_code = 70)
- **Updates**: BLS typically releases annual data with a 6-month lag
- **Suppressions**: Some data may be suppressed for disclosure reasons (marked as "N")

## Data Quality

The QCEW is considered one of the most comprehensive sources of employment data:
- Covers 95%+ of U.S. jobs
- Based on unemployment insurance tax records
- Provides detailed industry and geographic breakdowns
- Updated quarterly

## Troubleshooting

### Download Issues

If downloads fail:
1. Check your internet connection
2. Verify the BLS website is accessible: https://www.bls.gov/cew/
3. Try the manual download method described above
4. The script includes exponential backoff retry logic

### Processing Issues

If processing fails:
1. Check that ZIP files were downloaded completely (not just error pages)
2. Verify the ZIP files contain CSV files (not empty)
3. Check for updated QCEW file formats (column names may change)

## References

- BLS QCEW Home: https://www.bls.gov/cew/
- QCEW Data Files: https://www.bls.gov/cew/downloadable-data-files.htm
- QCEW Documentation: https://www.bls.gov/cew/about-data/documentation-guide.htm
- QCEW Area Codes: https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm

## Updates

- **2025-11-14**: Initial setup, download script created
- **Future**: Consider automating via GitHub Actions

---

For questions or issues, refer to the BLS QCEW documentation or contact the maintainer.
