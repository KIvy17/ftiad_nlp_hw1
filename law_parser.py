import re
import json
from typing import List, Dict, Optional
from fuzzywuzzy import fuzz


class LawLinkParser:
    def __init__(self, law_aliases: Dict):
        self.law_aliases = law_aliases
        self._build_law_index()
    
    def _build_law_index(self):
        """Создание индекса для быстрого поиска"""
        self.law_index = {}
        for law_id, aliases in self.law_aliases.items():
            for alias in aliases:
                normalized_alias = self._normalize_text(alias)
                if normalized_alias not in self.law_index:
                    self.law_index[normalized_alias] = []
                self.law_index[normalized_alias].append(int(law_id))
    
    def _normalize_text(self, text: str) -> str:
        """Нормализация текста"""
        return re.sub(r'\s+', ' ', text.lower().strip())
    
    def _find_law_id(self, law_text: str) -> Optional[int]:
        """Поиск ID закона"""
        if not law_text:
            return None
            
        normalized_law = self._normalize_text(law_text)
        
        # Точное совпадение
        if normalized_law in self.law_index:
            return self.law_index[normalized_law][0]
        
        # Частичное совпадение
        for normalized_alias, law_ids in self.law_index.items():
            if normalized_alias in normalized_law or normalized_law in normalized_alias:
                return law_ids[0]
        
        # Нечеткое сопоставление
        best_score = 0
        best_law_id = None
        
        for law_id, aliases in self.law_aliases.items():
            for alias in aliases:
                normalized_alias = self._normalize_text(alias)
                score = fuzz.ratio(normalized_law, normalized_alias)
                
                if score > best_score and score > 50:
                    best_score = score
                    best_law_id = int(law_id)
        
        return best_law_id
    
    def _clean_number(self, text: str) -> Optional[str]:
        """Очистка номера - сохраняет цифры, буквы, точки, дефисы"""
        if not text:
            return None
        
        # Удаляем лишние пробелы и оставляем только нужные символы
        cleaned = re.sub(r'[^\dа-яёa-z\.\-]', '', text.strip().lower())
        return cleaned if cleaned else None
    
    def _parse_multiple_numbers(self, text: str) -> List[str]:
        """Парсинг множественных номеров через запятую и 'и'"""
        if not text:
            return []
        
        # Разделяем по запятой и "и"
        text = text.replace(' и ', ', ')
        parts = [part.strip() for part in re.split(r'[,\s]+и\s+|,', text)]
        
        result = []
        for part in parts:
            cleaned = self._clean_number(part)
            if cleaned:
                result.append(cleaned)
        
        return result if result else [self._clean_number(text)]
    
    def extract_law_links(self, text: str) -> List[Dict]:
        """Извлечение юридических ссылок"""
        links = []
        seen_links = set()
        
        # Паттерны для различных форматов ссылок
        patterns = [
            # С подпунктами и пунктами: пп. я, 26 п. ъ ст. 1048.15-8 Воздушного кодекса
            r'(?:подпункт[а-я]*|пп\.?)\s+([а-яё\d\s,и\-\.]+?)\s+(?:пункт[а-я]*|п\.?)\s+([а-яё\d\s,и\-\.]+?)\s+(?:статьи|ст\.?)\s+(\d+(?:\.\d+)?(?:\-\d+)?)\s+(.+?[Кк]одекс[а-я]*|.+?[Зз]акон[а-я]*|.+?ФЗ|.+?Указ[а-я]*)',
            
            # С пунктами: п. 24 ст. 489 Воздушного кодекса РФ
            r'(?:пункт[а-я]*|п\.?)\s+([а-яё\d\s,и\-\.]+?)\s+(?:статьи|ст\.?)\s+(\d+(?:\.\d+)?(?:\-\d+)?)\s+(.+?[Кк]одекс[а-я]*|.+?[Зз]акон[а-я]*|.+?ФЗ|.+?Указ[а-я]*)',
            
            # Списки статей: ст. 158, 1784, 730.11 и 1287.2 Налогового кодекса
            r'(?:статьи|ст\.?)\s+([\d\.,\-\sи]+)\s+(.+?[Кк]одекс[а-я]*|.+?[Зз]акон[а-я]*|.+?ФЗ|.+?Указ[а-я]*)',
            
            # Простые случаи: ст. 115.13 Кодекса внутреннего водного транспорта
            r'(?:статья|ст\.?)\s+(\d+(?:\.\d+)?(?:\-\d+)?)\s+(.+?[Кк]одекс[а-я]*|.+?[Зз]акон[а-я]*|.+?ФЗ|.+?Указ[а-я]*)',
            
            # С частями: часть 3, ст. 30.1 КоАП РФ
            r'часть\s+(\d+(?:\.\d+)?)\s*,?\s*(?:статья|ст\.?)\s+(\d+(?:\.\d+)?(?:\-\d+)?)\s+(.+?[Кк]одекс[а-я]*|.+?[Зз]акон[а-я]*|.+?ФЗ|.+?Указ[а-я]*)',
            
            # Нормы: нормы ст. 211 АПК РФ
            r'нормы?\s+(?:статьи|ст\.?)\s+(\d+(?:\.\d+)?(?:\-\d+)?)\s+(.+?[Кк]одекс[а-я]*|.+?[Зз]акон[а-я]*|.+?ФЗ|.+?Указ[а-я]*)',
            
            # Короткие сокращения: ст. 10 НК РФ
            r'(?:статья|ст\.?)\s+(\d+(?:\.\d+)?(?:\-\d+)?)\s+([А-Я]{2,5}(?:\s+РФ)?)',
        ]
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            
            for match in matches:
                groups = match.groups()
                
                if len(groups) == 2:
                    # Может быть список статей или простая ссылка
                    first, law_text = groups
                    law_id = self._find_law_id(law_text)
                    
                    if law_id is None:
                        continue
                    
                    # Проверяем, это список статей?
                    if ',' in first or ' и ' in first:
                        # Список статей: ст. 158, 1784, 730.11
                        articles = self._parse_multiple_numbers(first)
                        for article in articles:
                            link_tuple = (law_id, article, None, None)
                            if link_tuple not in seen_links:
                                seen_links.add(link_tuple)
                                links.append({
                                    'law_id': law_id,
                                    'article': article,
                                    'point_article': None,
                                    'subpoint_article': None
                                })
                    else:
                        # Одна статья
                        article = self._clean_number(first)
                        if article:
                            link_tuple = (law_id, article, None, None)
                            if link_tuple not in seen_links:
                                seen_links.add(link_tuple)
                                links.append({
                                    'law_id': law_id,
                                    'article': article,
                                    'point_article': None,
                                    'subpoint_article': None
                                })
                
                elif len(groups) == 3:
                    # п. 1 ст. 12 НК РФ или часть 3 ст. 30.1
                    point_text, article_text, law_text = groups
                    law_id = self._find_law_id(law_text)
                    
                    if law_id is None:
                        continue
                    
                    article = self._clean_number(article_text)
                    
                    # Проверяем множественные пункты
                    if ',' in point_text or ' и ' in point_text:
                        points = self._parse_multiple_numbers(point_text)
                        for point in points:
                            if article:
                                link_tuple = (law_id, article, point, None)
                                if link_tuple not in seen_links:
                                    seen_links.add(link_tuple)
                                    links.append({
                                        'law_id': law_id,
                                        'article': article,
                                        'point_article': point,
                                        'subpoint_article': None
                                    })
                    else:
                        point = self._clean_number(point_text)
                        if article:
                            link_tuple = (law_id, article, point, None)
                            if link_tuple not in seen_links:
                                seen_links.add(link_tuple)
                                links.append({
                                    'law_id': law_id,
                                    'article': article,
                                    'point_article': point,
                                    'subpoint_article': None
                                })
                
                elif len(groups) == 4:
                    # пп. 1, 2, 3 п. 2 ст. 3 НК РФ
                    subpoint_text, point_text, article_text, law_text = groups
                    law_id = self._find_law_id(law_text)
                    
                    if law_id is None:
                        continue
                    
                    article = self._clean_number(article_text)
                    point = self._clean_number(point_text)
                    
                    # Обработка множественных подпунктов
                    if ',' in subpoint_text or ' и ' in subpoint_text:
                        subpoints = self._parse_multiple_numbers(subpoint_text)
                        for subpoint in subpoints:
                            if article:
                                link_tuple = (law_id, article, point, subpoint)
                                if link_tuple not in seen_links:
                                    seen_links.add(link_tuple)
                                    links.append({
                                        'law_id': law_id,
                                        'article': article,
                                        'point_article': point,
                                        'subpoint_article': subpoint
                                    })
                    else:
                        subpoint = self._clean_number(subpoint_text)
                        if article:
                            link_tuple = (law_id, article, point, subpoint)
                            if link_tuple not in seen_links:
                                seen_links.add(link_tuple)
                                links.append({
                                    'law_id': law_id,
                                    'article': article,
                                    'point_article': point,
                                    'subpoint_article': subpoint
                                })
        
        return links