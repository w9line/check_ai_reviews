# # from transformers import (
# #     AutoTokenizer,
# #     AutoModelForSequenceClassification,
# #     TrainingArguments,
# #     Trainer
# # )
# # from datasets import Dataset
# # from sklearn.metrics import accuracy_score
# # import pandas as pd
# # import numpy as np

# # # ----- Загрузка данных -----
# # df = pd.read_csv("reviews.csv")
# # df["label"] = df["label"].map({"OR": 0, "CG": 1})
# # dataset = Dataset.from_pandas(df).train_test_split(test_size=0.2)

# # # ----- Модель и токенизатор -----
# # # model_name = "DeepPavlov/rubert-base-cased"
# # model_name = "cointegrated/rubert-tiny2"
# # tokenizer = AutoTokenizer.from_pretrained(model_name)
# # model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=2)

# # def tokenize(batch):
# #     return tokenizer(batch["text"], truncation=True, padding=True, max_length=64)

# # dataset = dataset.map(tokenize, batched=True)

# # # ----- Метрика -----
# # def compute_metrics(eval_pred):
# #     predictions, labels = eval_pred
# #     predictions = np.argmax(predictions, axis=1)
# #     return {"accuracy": accuracy_score(labels, predictions)}

# # # ----- Обучение -----
# # training_args = TrainingArguments(
# #     output_dir="./results",
# #     num_train_epochs=2,
# #     per_device_train_batch_size=4,
# #     per_device_eval_batch_size=2,
# #     eval_strategy="epoch",
# #     save_strategy="epoch",
# #     load_best_model_at_end=True,
# #     metric_for_best_model="eval_accuracy",
# #     greater_is_better=True,
# #     logging_steps=10,
# #     report_to="none",
# # )

# # trainer = Trainer(
# #     model=model,
# #     args=training_args,
# #     train_dataset=dataset["train"],
# #     eval_dataset=dataset["test"],
# #     tokenizer=tokenizer,
# #     compute_metrics=compute_metrics,
# # )

# # trainer.train()


# from transformers import (
#     AutoTokenizer,
#     AutoModelForSequenceClassification,
#     TrainingArguments,
#     Trainer,
#     EarlyStoppingCallback,
# )
# from datasets import Dataset, Features, Value, ClassLabel
# from sklearn.metrics import accuracy_score, precision_recall_fscore_support
# import pandas as pd
# import numpy as np

# df = pd.read_csv("reviews.csv")

# print("Распределение классов:")
# print(df["label"].value_counts())

# df["label"] = df["label"].map({"OR": 0, "CG": 1})
# if df["label"].isnull().any():
#     raise ValueError("Обнаружены неизвестные метки! Проверьте файл reviews.csv.")

# features = Features({
#     "text": Value("string"),
#     "label": ClassLabel(names=["OR", "CG"])  
# })

# dataset = Dataset.from_pandas(df, features=features).train_test_split(
#     test_size=0.2, 
#     seed=42, 
#     stratify_by_column="label"  
# )

# model_name = "cointegrated/rubert-tiny2"
# # model_name = "DeepPavlov/rubert-base-cased"

# tokenizer = AutoTokenizer.from_pretrained(model_name)

# sample_texts = df["text"].sample(min(1000, len(df)), random_state=42).tolist()
# token_lengths = [len(tokenizer.encode(text, truncation=True)) for text in sample_texts]
# max_length = min(int(np.percentile(token_lengths, 95)), 256)

# def tokenize(batch):
#     return tokenizer(
#         batch["text"],
#         truncation=True,
#         padding=True,
#         max_length=max_length,
#     )

# dataset = dataset.map(tokenize, batched=True, batch_size=1000)

# def compute_metrics(eval_pred):
#     logits, labels = eval_pred
#     predictions = np.argmax(logits, axis=1)
#     precision, recall, f1, _ = precision_recall_fscore_support(labels, predictions, average="binary")
#     acc = accuracy_score(labels, predictions)
#     return {
#         "accuracy": acc,
#         "f1": f1,
#         "precision": precision,
#         "recall": recall,
#     }

# training_args = TrainingArguments(
#     output_dir="./results",
#     num_train_epochs=3,
#     per_device_train_batch_size=8,
#     per_device_eval_batch_size=32,
#     eval_strategy="epoch",
#     save_strategy="epoch",
#     load_best_model_at_end=True,
#     metric_for_best_model="eval_f1",
#     greater_is_better=True,
#     logging_steps=20,
#     report_to="none",
#     warmup_ratio=0.1,
#     weight_decay=0.01,
#     learning_rate=5e-5,
#     seed=12,
# )

# trainer = Trainer(
#     model=AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=2),
#     args=training_args,
#     train_dataset=dataset["train"],
#     eval_dataset=dataset["test"],
#     processing_class=tokenizer,
#     compute_metrics=compute_metrics,
#     callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
# )

# trainer.train()

# trainer.save_model("./best_model")
# tokenizer.save_pretrained("./best_model")

# print(f"\nЛучшая метрика (F1): {trainer.state.best_metric:.5f}")
# print(f"Лучшая модель: {trainer.state.best_model_checkpoint}")


from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
    EarlyStoppingCallback,
)
from datasets import Dataset, Features, Value, ClassLabel
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
import pandas as pd
import numpy as np
import os

def train_and_evaluate_model(model_name: str, output_dir: str):
    df = pd.read_csv("reviews.csv")
    print(df["label"].value_counts())
    df["label"] = df["label"].map({"OR": 0, "CG": 1})


    features = Features({
        "text": Value("string"),
        "label": ClassLabel(names=["OR", "CG"])  
    })

    dataset = Dataset.from_pandas(df, features=features).train_test_split(
        test_size=0.4, 
        seed=12, 
        stratify_by_column="label"  
    )

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    sample_texts = df["text"].sample(min(1000, len(df)), random_state=42).tolist()
    token_lengths = [len(tokenizer.encode(text, truncation=True)) for text in sample_texts]
    max_length = min(int(np.percentile(token_lengths, 95)), 512)
    print(f"{max_length}")

    def tokenize(batch):
        return tokenizer(
            batch["text"],
            truncation=True,
            padding=True,
            max_length=max_length,
        )

    dataset = dataset.map(tokenize, batched=True, batch_size=1000)

    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        predictions = np.argmax(logits, axis=1)
        precision, recall, f1, _ = precision_recall_fscore_support(labels, predictions, average="binary")
        acc = accuracy_score(labels, predictions)
        return {
            "accuracy": acc,
            "f1": f1,
            "precision": precision,
            "recall": recall,
        }

    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=30,
        per_device_train_batch_size=8,
        per_device_eval_batch_size=32,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="eval_f1",
        greater_is_better=True,
        logging_steps=20,
        report_to="none",  
        warmup_ratio=0.2,
        weight_decay=0.1,
        learning_rate=2e-5,
        seed=12,
    )

    model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=2)

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset["train"],
        eval_dataset=dataset["test"],
        tokenizer=tokenizer,  #
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=3)],
    )

    train_result = trainer.train()

    trainer.save_model(os.path.join(output_dir, "best_model"))
    tokenizer.save_pretrained(os.path.join(output_dir, "best_model"))
    final_metrics = trainer.evaluate()
    print(f"Accuracy : {final_metrics['eval_accuracy']:.5f}")
    print(f"Precision: {final_metrics['eval_precision']:.5f}")
    print(f"Recall   : {final_metrics['eval_recall']:.5f}")
    print(f"F1       : {final_metrics['eval_f1']:.5f}")
    print(f"лучшая моделька: {trainer.state.best_model_checkpoint}")

    log_history = trainer.state.log_history
    log_df = pd.DataFrame([
        entry for entry in log_history 
        if 'eval_f1' in entry  #
    ])
    log_df.to_csv(os.path.join(output_dir, "training_logs.csv"), index=False)

    return final_metrics

if __name__ == "__main__":
    models = [
        ("cointegrated/rubert-tiny2", "./results_rubert_tiny2"),
        # ("DeepPavlov/rubert-base-cased", "./results_rubert_base"),
    ]

    all_results = {}
    for model_name, out_dir in models:
        metrics = train_and_evaluate_model(model_name, out_dir)
        all_results[model_name] = metrics

    for model, metrics in all_results.items():
        print(f"  Accuracy : {metrics['eval_accuracy']:.5f}")
        print(f"  F1       : {metrics['eval_f1']:.5f}")
        print(f"  Precision: {metrics['eval_precision']:.5f}")
        print(f"  Recall   : {metrics['eval_recall']:.5f}")