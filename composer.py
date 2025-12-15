from transformers import pipeline, AutoModelForSequenceClassification, AutoTokenizer
import torch
import parse
import json
tokenizer = AutoTokenizer.from_pretrained("cointegrated/rubert-tiny2")
model = AutoModelForSequenceClassification.from_pretrained("./best_model")

if torch.cuda.is_available() and torch.__version__ >= "2.0":
    try:
        model = torch.compile(model)
    except Exception as e:
        print("torch.compile не сработал, продолжаем без него:", e)

classifier = pipeline(
    "text-classification",
    model=model,
    tokenizer=tokenizer,
    device=0 if torch.cuda.is_available() else -1,
    truncation=True,
    max_length=512
)

def check_ai(string: str):
    result = classifier(string)[0]
    label = 0 if result['label'] == 'LABEL_0' else 1
    return [label, result['score']]

def check_data(data: dict) -> dict:
    try:
        ai, score = check_ai(str(data['full_text']))
        data['is_ai'] = bool(ai)
        data['score'] = score
    except Exception as e:
        print(f"Ошибка при обработке: {e}")
        data['is_ai'] = "error"
    return data

def main(id):
    id = str(id)
    data = parse.main(id)[2]
    print(data)
    result = [check_data(item) for item in data]
    return result

# output_data = main(355711137)

# with open('data.json', 'w', encoding='utf-8') as f:
#     json.dump(output_data, f, ensure_ascii=False, indent=2)


# print(main('https://www.wildberries.ru/catalog/260797917/detail.aspx'))