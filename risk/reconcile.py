"""Recover missing order keys from a verified copy of the public release."""
import pandas as pd

from risk.data import DATE, ID, INPUTS, TARGET, aggregate


def reconcile(attachment, reference):
    attached = pd.read_csv(attachment, encoding="latin-1")
    shared = attached.columns.tolist()
    public = pd.read_csv(reference, encoding="latin-1", usecols=[*shared, ID, DATE])
    # The attachment is shuffled and stores some numeric fields at lower precision.
    # Normalize both sides, then prove a complete one-to-one mapping.
    attachment_values = attached.round(3)
    reference_values = public[shared].round(3)
    attached_keys = pd.util.hash_pandas_object(attachment_values, index=False)
    reference_keys = pd.util.hash_pandas_object(reference_values, index=False)
    if (not attached_keys.is_unique or not reference_keys.is_unique
            or len(attached_keys) != len(reference_keys)
            or not attached_keys.isin(reference_keys).all()):
        raise ValueError("The attachment does not match the reference one-to-one.")
    aligned = public.set_index(reference_keys).loc[attached_keys]
    matched_values = aligned[shared].reset_index(drop=True).round(3)
    if not attachment_values.equals(matched_values):
        raise ValueError("Matched row values differ after normalization.")
    restored = attached.assign(**{ID: aligned[ID].astype(str).to_numpy(),
                                  DATE: aligned[DATE].to_numpy()})
    return aggregate(restored[INPUTS + [TARGET, "Delivery Status"]], labeled=True)
