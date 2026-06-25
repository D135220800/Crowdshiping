import pandas as pd
from pathlib import Path

path = Path('data/Crowdshipping_Training_Data.xlsx')
print('exists', path.exists())
if path.exists():
    xl = pd.ExcelFile(path, engine='openpyxl')
    print('sheets', xl.sheet_names)
    df = pd.read_excel(path, sheet_name='Flux_GNN', engine='openpyxl')
    print('columns', list(df.columns))
    print(df.head(2).to_dict(orient='records'))
