import os
import pandas as pd
import json
import zipfile
from fastapi import UploadFile, HTTPException
from fastapi.responses import FileResponse
from sklearn.model_selection import train_test_split
from app.shared.client_service import ClientService
from app.shared.usage_token import get_usage_limit

async def finetuning_file_generator_service(client_uuid: str, user_id: str, file: UploadFile, training_percentage: float):
    """
    Converts an uploaded CSV or Excel file to JSONL, splits into train/test sets, 
    and packages the outputs into a ZIP file.

    Parameters:
        client_uuid (str): The client UUID.
        user_id (str): The user ID.
        file (UploadFile): The uploaded file (CSV or Excel).
        training_percentage (float): The percentage of data to use for training (0-100).
    """
    # Validate input file type
    if file.content_type not in ["application/vnd.ms-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "text/csv"]:
        raise HTTPException(status_code=400, detail="Invalid file type. Only CSV or Excel files are allowed.")

    # Validate training_percentage range
    if not (0 < training_percentage < 100):
        raise HTTPException(status_code=400, detail="Test percentage must be between 0 and 100.")

    # Get client information
    client_info = await ClientService.get_client_info(client_uuid)

    # Check if LLaMA resource exists
    llama_resource = next(
        (res for res in client_info.get("appResources", []) if res["name"] == "LLama"), None
    )
    if not llama_resource:
        raise HTTPException(status_code=404, detail="LLaMA resource not found in appResources.")

    # Check if Billing resource exists and verify usage limits
    billing_resource = next(
        (res for res in client_info.get("appResources", []) if res["name"] == "Billing"), None
    )
    if not billing_resource:
        raise HTTPException(status_code=404, detail="Billing resource not found in appResources.")

    usage_limit = await get_usage_limit(billing_resource["host"], client_uuid)
    if not usage_limit:
        raise HTTPException(status_code=500, detail="Failed to retrieve usage limits.")

    # Prepare directories for processing
    base_dir = "file_conversion_temp"
    splits_dir = os.path.join(base_dir, "splits")
    os.makedirs(splits_dir, exist_ok=True)

    # Save the uploaded file
    input_file_path = os.path.join(base_dir, file.filename)
    with open(input_file_path, "wb") as f:
        f.write(await file.read())

    # Generate output JSONL file paths
    complete_file = os.path.join(splits_dir, "finetune-complete.jsonl")
    train_file = os.path.join(splits_dir, "finetune-train.jsonl")
    test_file = os.path.join(splits_dir, "finetune-test.jsonl")

    # Convert file to JSONL and split the dataset
    try:
        convert_csv_or_excel_to_jsonl(input_file_path, complete_file)
        split_jsonl(complete_file, train_file, test_file, test_size=training_percentage / 100.0)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Create a ZIP file containing the converted files
    zip_path = os.path.join(base_dir, "finetuning_files.zip")
    with zipfile.ZipFile(zip_path, "w") as zipf:
        zipf.write(complete_file, "finetune-complete.jsonl")
        zipf.write(train_file, "finetune-train.jsonl")
        zipf.write(test_file, "finetune-test.jsonl")

    # Cleanup: Remove temporary files
    os.remove(input_file_path)
    os.remove(complete_file)
    os.remove(train_file)
    os.remove(test_file)

    return FileResponse(zip_path, filename="finetuning_files.zip")


def convert_csv_or_excel_to_jsonl(input_file: str, output_file: str):
    """
    Converts a CSV or Excel file to a JSONL file.

    Parameters:
        input_file (str): Path to the input CSV or Excel file.
        output_file (str): Path to the output JSONL file.
    """
    # Determine file type and read it
    if input_file.endswith('.csv'):
        df = pd.read_csv(input_file)
    elif input_file.endswith('.xlsx') or input_file.endswith('.xls'):
        df = pd.read_excel(input_file)
    else:
        raise ValueError("Unsupported file type. Provide a .csv or .xlsx file.")

    # Convert each DataFrame row to JSONL
    with open(output_file, 'w', encoding='utf-8') as jsonl_file:
        for _, row in df.iterrows():
            record = row.dropna().to_dict()  # Convert row to dict, dropping NaN values
            jsonl_file.write(json.dumps(record, ensure_ascii=False) + '\n')


def split_jsonl(input_file: str, train_output_file: str, test_output_file: str, test_size: float):
    """
    Splits a JSONL file into train and test sets.

    Parameters:
        input_file (str): Path to the input JSONL file.
        train_output_file (str): Path to the output train JSONL file.
        test_output_file (str): Path to the output test JSONL file.
        test_size (float): Proportion of the dataset to include in the test split.
    """
    # Read JSONL file into a DataFrame
    with open(input_file, 'r', encoding='utf-8') as f:
        data = [json.loads(line) for line in f]

    df = pd.DataFrame(data)

    # Split the dataset
    train_df, test_df = train_test_split(df, test_size=test_size, random_state=42)

    # Write train set to JSONL
    with open(train_output_file, 'w', encoding='utf-8') as jsonl_file:
        for _, row in train_df.iterrows():
            record = row.dropna().to_dict()  # Convert row to dict, dropping NaN values
            jsonl_file.write(json.dumps(record, ensure_ascii=False) + '\n')

    # Write test set to JSONL
    with open(test_output_file, 'w', encoding='utf-8') as jsonl_file:
        for _, row in test_df.iterrows():
            record = row.dropna().to_dict()  # Convert row to dict, dropping NaN values
            jsonl_file.write(json.dumps(record, ensure_ascii=False) + '\n')
