import requests
import pandas as pd
import csv
import json
import time
from urllib.parse import urlparse, parse_qs

def get_imt_id_by_sku_contain(sku,bus):
    if len(sku)==9:
        sku_1=sku[:4]
        sku_2=sku[:6]
    elif len(sku)==8:
        sku_1=sku[:3]
        sku_2=sku[:5]
    elif len(sku)==7:
        sku_1=sku[:2]
        sku_2=sku[:4]
    url=f'https://basket-{bus}.wbbasket.ru/vol{sku_1}/part{sku_2}/{sku}/info/ru/card.json'
    print(url)
    'https://basket-16.wbbasket.ru/vol2607/part260797/260797917/info/ru/card.json'
    'https://basket-60.wbbasket.ru/vol9636/part963632/96363215/info/ru/card.json'
    
    # url = f"https://pin.wb.ru/pin-user-api/api/v1/pin/w/card/detail?appType=1&curr=rub&dest=-1257786&nm={sku}"
    print(bus)
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
        'Referer': f'https://www.wildberries.ru/catalog/{sku}/detail.aspx',
        'Connection': 'keep-alive'
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=1)
        response.raise_for_status()
        data = response.json()
        # print(data)
        if data['imt_id']:
            imt_id = data['imt_id']
            brand = data['vendor_code']
            name = data['imt_name']
            return imt_id, brand, name
        else:
            return None, None, None
            
    except Exception as e:
        return None, None, None

def get_imt_id_by_sku(sku):
    i = 0
    brand = None
    while brand is None and i<80:
        i += 1
        print(i)
        padded_i = f"{i:02d}"
        data, brand, name = get_imt_id_by_sku_contain(str(sku), padded_i)
    return data, brand, name

    
def get_feedbacks_by_imt_id(imt_id):
    for i in range(1, 7):  # feedbacks1.wb.ru ... feedbacks6.wb.ru
        url = f"https://feedbacks{i}.wb.ru/feedbacks/v2/{imt_id}"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            'Referer': 'https://www.wildberries.ru/',
            'Connection': 'keep-alive'
        }
        
        try:
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                print(url)
                if 'feedbacks' in data and data['feedbacks']!=None:
                    return data
                else:
                    continue  
        except Exception as e:
            continue  
    
    return None  

def save_feedbacks_to_csv(feedbacks, product_info, filename="wildberries_feedbacks.csv"):
    if not feedbacks:
        return False
    
    csv_data = []
    for fb in feedbacks:


        pros = fb.get('pros', '').strip()
        cons = fb.get('cons', '').strip()

        if not pros and not cons:
            continue

        full_text = ""
        if pros and pros != "Нет":
            full_text += pros
        if cons and cons != "Нет":
            if full_text:
                full_text += " "
            full_text += cons

        if not full_text.strip():
            continue

        row = {
            'product_id': product_info['imt_id'],
            # 'product_name': product_info['name'],
            # 'product_brand': product_info['brand'],
            # 'feedback_id': fb.get('id'),
            'rating': fb.get('productValuation', 0),
            # 'date': fb.get('createdDate', ''),
            # 'pros': pros,
            # 'cons': cons,
            'full_text': full_text,  # ← полное тело отзыва
            # 'likes': fb.get('likes', 0),
            # 'dislikes': fb.get('dislikes', 0),
            # 'verified_purchase': 'Да' if fb.get('verified', False) else 'Нет',
            # 'size_name': fb.get('sizeInfo', {}).get('name', ''),
            # 'color_name': fb.get('color', ''),
            # 'photos_count': len(fb.get('photoLinks', []))
        }
        csv_data.append(row)
    
    try:
        with open(filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
            fieldnames = csv_data[0].keys()
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter=';')
            
            writer.writeheader()
            for row in csv_data:
                writer.writerow(row)
        
        avg_rating = sum([row['rating'] for row in csv_data]) / len(csv_data) if csv_data else 0
        return True
        
    except Exception as e:
        return False

def has_text(fb):
    pros = fb.get('pros', '').strip()
    cons = fb.get('cons', '').strip()

    if not pros and not cons:
        return False

    full_text = ""
    if pros and pros != "Нет":
        full_text += pros
    if cons and cons != "Нет":
        if full_text:
            full_text += " "
        full_text += cons

    return bool(full_text.strip())

def parse_wb_url(wb_url):
    try:
        parsed_url = urlparse(wb_url)
        
        path_parts = parsed_url.path.split('/')
        for i, part in enumerate(path_parts):
            if part == 'catalog' and i + 1 < len(path_parts):
                sku = path_parts[i + 1]
                if sku.isdigit():
                    return sku
        
        query_params = parse_qs(parsed_url.query)
        if 'nm' in query_params:
            return query_params['nm'][0]
        
        return None
        
    except Exception as e:
        return None

def main(input_val):
    if input_val.isdigit():
        sku = input_val
    else:
        sku = parse_wb_url(input_val)
    
    if not sku:
        return 0, 0, []
    
    imt_id, brand, name = get_imt_id_by_sku(sku)
    if not imt_id:
        return 0, 0, []
    
    feedbacks_data = get_feedbacks_by_imt_id(imt_id)
    if not feedbacks_data:
        return 0, 0, []
    
    feedbacks = feedbacks_data['feedbacks']
    if feedbacks == None:
        return 0,0,[]
    total = len(feedbacks)
    
    product_info = {
        'imt_id': imt_id,
        'brand': brand,
        'name': name,
        'sku': sku
    }
    
    filtered_feedbacks = [fb for fb in feedbacks if has_text(fb)]
    text_count = len(filtered_feedbacks)
    
    rows = []
    for fb in filtered_feedbacks:
        pros = fb.get('pros', '').strip()
        cons = fb.get('cons', '').strip()

        full_text = ""
        if pros and pros != "Нет":
            full_text += pros
        if cons and cons != "Нет":
            if full_text:
                full_text += " "
            full_text += cons

        row = {
            'product_id': product_info['imt_id'],
            'rating': fb.get('productValuation', 0),
            'full_text': full_text,
        }
        rows.append(row)
    
    return total, text_count, rows


# cnt,cnt_txt,data=get_imt_id_by_sku("96363215")

print(main("90492850"))
                                            #    260797917