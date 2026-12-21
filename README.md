# Adversarial AI: Attacks, Mitigations and Defense Strategies

Working notebooks and exercises as I build through the Packt book
[*Adversarial AI – Attacks, Mitigations and Defense Strategies*](https://github.com/PacktPublishing/Adversarial-AI---Attacks-Mitigations-and-Defense-Strategies)
by John Sotiropoulos.

## Environment

The book's original pins target Python 3.10 from 2022. This repo uses a refreshed
set that works on current tooling.

| Component | Version | Note |
|---|---|---|
| Python | 3.12 | Required. TensorFlow 2.16.2 has no wheels for 3.13. |
| TensorFlow | 2.16.2 | Last release with macOS Intel (x86_64) wheels. |
| tf-keras | 2.16.0 | Legacy Keras 2, matching the book. Selected with `TF_USE_LEGACY_KERAS=1`. |
| NumPy | 1.26.x | Capped below 2.0 by TensorFlow 2.16. |
| Adversarial Robustness Toolbox | 1.20+ | Attacks and defenses used in later chapters. |
| scikit-learn, pandas, matplotlib, Pillow, Flask | current | |

On Apple Silicon or Linux you can likely use a newer TensorFlow. Adjust the pin in
`requirements.txt` if so.

## Setup

```bash
# macOS with Homebrew
brew install python@3.12

git clone https://github.com/vhatewar/adversarial-ai.git
cd adversarial-ai

python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Register the Jupyter kernel with the legacy-Keras switch baked in
python -m ipykernel install --user --name=secure-ai --display-name="Secure AI" \
  --env TF_USE_LEGACY_KERAS 1 --env TF_CPP_MIN_LOG_LEVEL 2

# Launch
jupyter lab
```

Select the **Secure AI** kernel when opening a notebook.

## Notebooks

| Notebook | Description |
|---|---|
| `wine_dataset_exploration.ipynb` | Load the scikit-learn wine dataset into pandas and preview features and classes. |
| `wine_classifiers.ipynb` | Train/test split, decision tree and random forest baselines, feature standardization, one-hot targets, and a small Keras neural network on the wine dataset. |
| `simple-cnn-cifar10.ipynb` | Chapter 2: CIFAR-10 CNN image classifier end to end: data exploration, normalisation, training, evaluation with a confusion matrix, and file-based deployment. Epoch count is configurable via `EPOCHS`. |

More will be added chapter by chapter.

## Notes

- TensorFlow prints a `cpu_feature_guard` message about AVX2 and FMA on import. It is
  informational. Set `TF_CPP_MIN_LOG_LEVEL=2` before importing to silence it.
- The notebooks run on Keras 2 via `tf-keras`, selected by `TF_USE_LEGACY_KERAS=1`. The
  Secure AI kernelspec sets this automatically, and each notebook also sets it in its first
  cell. Keras 3.16, which pip installs alongside TensorFlow 2.16, cannot save models with the
  numpy 1.x that TensorFlow 2.16 requires (`ValueError: NoneType copy mode not allowed`).
- The CIFAR-10 notebook trains for 100 epochs by default, as in the book. On a CPU, launch
  Jupyter with `EPOCHS=10 jupyter lab` (or edit the first cell) for a faster run.
- ART warns that PyTorch is not installed. Only two certified-defense modules need it,
  and the book does not use them.
