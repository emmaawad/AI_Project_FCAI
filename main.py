import os
import subprocess
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_PATH = os.path.join(PROJECT_DIR, "dataset.csv")
CLEAN_PATH = os.path.join(PROJECT_DIR, "dataset_clean.csv")
APP_PATH = os.path.join(PROJECT_DIR, "visualization.py")


def ensure_clean_dataset():
    if os.path.exists(CLEAN_PATH) or not os.path.exists(RAW_PATH):
        return
    sys.path.insert(0, PROJECT_DIR)
    from datapreprocessing import preprocess
    preprocess(RAW_PATH, CLEAN_PATH)


def main():
    os.chdir(PROJECT_DIR)
    ensure_clean_dataset()
    try:
        import streamlit
    except ImportError:
        print("Streamlit is not installed. Run: pip install streamlit altair pandas")
        return
    subprocess.run([sys.executable, "-m", "streamlit", "run", APP_PATH], check=False)


if __name__ == "__main__":
    main()
