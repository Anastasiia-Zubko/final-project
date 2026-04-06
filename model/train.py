import pickle
from pathlib import Path


def main() -> None:
    model = {"weights": [0.5, 1.2, -0.3], "bias": 0.1}
    output_path = Path(__file__).resolve().parent / "model.pkl"

    with output_path.open("wb") as model_file:
        pickle.dump(model, model_file)

    print(f"Model saved to {output_path}")


if __name__ == "__main__":
    main()
