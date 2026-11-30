import numpy as np
import pandas as pd
import joblib
import sklearn
import xgboost

from pathlib import Path

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import accuracy_score, classification_report

from xgboost import XGBClassifier


# ==========================================
# 1. PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = Path(
    r"C:\Users\Dell\Downloads\chronic kidney disease_DATASET.csv"
)

BASE_DIR = Path(__file__).resolve().parent

MODEL_DIR = BASE_DIR / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = MODEL_DIR / "ckd_model.joblib"


# ==========================================
# 2. CHECK LIBRARY VERSIONS
# ==========================================

print("Python ML libraries:")
print("Scikit-learn:", sklearn.__version__)
print("XGBoost:", xgboost.__version__)
print("Joblib:", joblib.__version__)


# ==========================================
# 3. LOAD DATASET
# ==========================================

print("\nLoading CKD dataset...")

if not DATASET_PATH.exists():
    raise FileNotFoundError(
        f"Dataset not found: {DATASET_PATH}"
    )

df = pd.read_csv(DATASET_PATH)

df.columns = df.columns.str.strip().str.lower()

if "id" in df.columns:
    df.drop(columns=["id"], inplace=True)

print("Dataset shape:", df.shape)


# ==========================================
# 4. CLEAN DATA
# ==========================================

df = df.replace(
    ["?", " ?", "? ", "", " "],
    pd.NA
)

for column in df.columns:
    if df[column].dtype == "object":
        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
            .str.lower()
        )

# Original CKD numeric features
numeric_features = [
    "age", "bp", "sg", "al", "su",
    "bgr", "bu", "sc", "sod", "pot",
    "hemo", "pcv", "wc", "rc"
]

for column in numeric_features:
    if column in df.columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )


# ==========================================
# 5. CLEAN TARGET
# ==========================================

target = "classification"

if target not in df.columns:
    raise ValueError(
        "Dataset does not contain classification column."
    )

df[target] = (
    df[target]
    .astype("string")
    .str.strip()
    .str.lower()
)

df[target] = df[target].replace({
    "ckd": 1,
    "notckd": 0,
    "not ckd": 0
})

df[target] = pd.to_numeric(
    df[target],
    errors="coerce"
)

df = df.dropna(subset=[target])

df[target] = df[target].astype(int)

if not set(df[target].unique()).issubset({0, 1}):
    raise ValueError("Unexpected target labels.")

if df[target].nunique() != 2:
    raise ValueError("Dataset must contain both CKD classes.")


# ==========================================
# 6. FEATURES AND TARGET
# ==========================================

X = df.drop(columns=[target])
y = df[target]

# Convert categorical columns to consistent strings
categorical_columns = X.select_dtypes(
    include=["object", "string", "category"]
).columns.tolist()

for column in categorical_columns:
    X[column] = X[column].astype(object)
    X[column] = X[column].where(
        X[column].notna(), None
    )

numeric_columns = X.select_dtypes(
    include=["number"]
).columns.tolist()

print("\nNumeric features:", numeric_columns)
print("\nCategorical features:", categorical_columns)
print("\nTarget distribution:")
print(y.value_counts())


# ==========================================
# 7. PREPROCESSING
# ==========================================

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median"))
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(
        handle_unknown="ignore",
        sparse_output=False
    ))
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_columns),
    ("categorical", categorical_pipeline, categorical_columns)
])


# ==========================================
# 8. XGBOOST MODEL
# ==========================================

model = XGBClassifier(
    n_estimators=150,
    max_depth=4,
    learning_rate=0.05,
    subsample=0.9,
    colsample_bytree=0.9,
    objective="binary:logistic",
    eval_metric="logloss",
    random_state=42,
    n_jobs=-1
)


# ==========================================
# 9. COMPLETE PIPELINE
# ==========================================

pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("model", model)
])


# ==========================================
# 10. TRAIN / TEST SPLIT
# ==========================================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)


# ==========================================
# 11. TRAIN
# ==========================================

print("\nTraining CKD model...")

pipeline.fit(X_train, y_train)


# ==========================================
# 12. EVALUATE
# ==========================================

predictions = pipeline.predict(X_test)

print("\nMODEL TRAINING COMPLETE")

print(
    "Accuracy:",
    accuracy_score(y_test, predictions)
)

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        predictions,
        zero_division=0
    )
)


# ==========================================
# 13. SAVE COMPLETE PIPELINE
# ==========================================

joblib.dump(pipeline, MODEL_PATH)

print("\nModel saved at:")
print(MODEL_PATH)


# ==========================================
# 14. TEST SAVED MODEL
# ==========================================

print("\nTesting saved model...")

loaded_model = joblib.load(MODEL_PATH)

test_predictions = loaded_model.predict(X_test)

print("Model loaded successfully!")

print(
    "Saved model accuracy:",
    accuracy_score(y_test, test_predictions)
)

print("\nALL TRAINING TESTS COMPLETED!")
