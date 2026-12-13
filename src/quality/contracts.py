"""Phase 4: Pandera Data Contracts for Home Credit tables."""

from __future__ import annotations

from pandera.pandas import Check, Column, DataFrameSchema

# Contract for core columns of raw.application_train (validated in-memory on ~307K rows)
RAW_APPLICATION_TRAIN_CONTRACT = DataFrameSchema(
    columns={
        "SK_ID_CURR": Column(
            int,
            nullable=False,
            unique=True,
            checks=Check.gt(0),
            description="Unique loan application primary key",
        ),
        "TARGET": Column(
            int,
            nullable=False,
            checks=Check.isin([0, 1]),
            description="Binary default indicator (1 = payment difficulties, 0 = repaid)",
        ),
        "NAME_CONTRACT_TYPE": Column(
            str,
            nullable=False,
            checks=Check.isin(["Cash loans", "Revolving loans"]),
        ),
        "AMT_INCOME_TOTAL": Column(
            float,
            nullable=False,
            checks=Check.gt(0),
        ),
        "AMT_CREDIT": Column(
            float,
            nullable=False,
            checks=Check.gt(0),
        ),
        "AMT_ANNUITY": Column(
            float,
            nullable=True,
            checks=Check.gt(0),
        ),
        "DAYS_BIRTH": Column(
            int,
            nullable=False,
            checks=[Check.lt(-6570), Check.gt(-36525)],  # Age between 18 and 100 years
        ),
        "EXT_SOURCE_1": Column(
            float,
            nullable=True,
            checks=Check.in_range(0.0, 1.0, include_min=True, include_max=True),
        ),
        "EXT_SOURCE_2": Column(
            float,
            nullable=True,
            checks=Check.in_range(0.0, 1.0, include_min=True, include_max=True),
        ),
        "EXT_SOURCE_3": Column(
            float,
            nullable=True,
            checks=Check.in_range(0.0, 1.0, include_min=True, include_max=True),
        ),
    },
    strict=False,  # Allow remaining 112 columns while strictly enforcing core contract
    coerce=True,
)
