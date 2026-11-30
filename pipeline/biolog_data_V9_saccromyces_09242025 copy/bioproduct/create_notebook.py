import json

notebook = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Chem_Records Data Processing\n",
                "\n",
                "This notebook loads the Chem_Records.csv file, converts it to a dataframe, and shuffles the data."
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Import required libraries\n",
                "import pandas as pd\n",
                "import numpy as np\n",
                "import matplotlib.pyplot as plt\n",
                "from sklearn.utils import shuffle\n",
                "\n",
                "print(\"Libraries imported successfully!\")"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Load the Chem_Records.csv file\n",
                "df = pd.read_csv('Chem_Records.csv')\n",
                "\n",
                "# Display basic information about the dataframe\n",
                "print(\"Dataframe shape:\", df.shape)\n",
                "print(\"\\nFirst few rows:\")\n",
                "print(df.head())\n",
                "print(\"\\nDataframe info:\")\n",
                "print(df.info())\n",
                "print(\"\\nColumn names:\")\n",
                "print(df.columns.tolist())"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Shuffle the dataframe\n",
                "df_shuffled = df.sample(frac=1, random_state=42).reset_index(drop=True)\n",
                "\n",
                "print(\"Data shuffled successfully!\")\n",
                "print(\"\\nFirst few rows of shuffled data:\")\n",
                "print(df_shuffled.head())\n",
                "print(\"\\nLast few rows of shuffled data:\")\n",
                "print(df_shuffled.tail())"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Save the shuffled data to a new CSV file\n",
                "df_shuffled.to_csv('Chem_Records_shuffled.csv', index=False)\n",
                "print(\"Shuffled data saved to 'Chem_Records_shuffled.csv'\")"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Display some statistics about the data\n",
                "print(\"Data Statistics:\")\n",
                "print(f\"Total number of records: {len(df_shuffled)}\")\n",
                "print(f\"Number of unique chemical names: {df_shuffled['Chem Name'].nunique()}\")\n",
                "print(f\"Number of unique SMILES: {df_shuffled['SMILES'].nunique()}\")\n",
                "\n",
                "# Check for any missing values\n",
                "print(\"\\nMissing values:\")\n",
                "print(df_shuffled.isnull().sum())"
            ]
        }
    ],
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "codemirror_mode": {
                "name": "ipython",
                "version": 3
            },
            "file_extension": ".py",
            "mimetype": "text/x-python",
            "name": "python",
            "nbconvert_exporter": "python",
            "pygments_lexer": "ipython3",
            "version": "3.8.0"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 4
}

with open('bioproduct.ipynb', 'w') as f:
    json.dump(notebook, f, indent=1)

print('Notebook created successfully!')
