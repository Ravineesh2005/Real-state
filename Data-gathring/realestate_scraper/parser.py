import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup


class ListingParser:
    """Extract available listing text while preserving the source wording."""

    CARD_SELECTOR = 'div[class*="outerTupleWrap"]'

    @staticmethod
    def discover_total_pages(html: str):
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(" ", strip=True)
        match = re.search(r"Page\s+\d+\s+of\s+(\d+)", text, re.I)
        if match:
            return int(match.group(1))
        page_numbers = []
        for link in soup.select("a[href]"):
            match = re.search(r"page[-/](\d+)(?:\D|$)", link.get("href", ""), re.I)
            if match:
                page_numbers.append(int(match.group(1)))
        return max(page_numbers) if page_numbers else None

    def parse_page(self, html: str, page_number: int) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        return [self.parse_card(card, page_number) for card in soup.select(self.CARD_SELECTOR)]

    @staticmethod
    def parse_card(card, page_number: int) -> dict:
        def safe(function):
            try:
                value = function()
                return value if value not in ("", []) else None
            except Exception:
                return None

        def text_for(class_name):
            node = card.find(class_=class_name)
            return node.get_text(" ", strip=True) if node else None

        def listing_link():
            link = (card.select_one("a.tupleNew__propertyHeading[href]")
                    or card.select_one("a[href*='npxid']") or card.select_one("a[href]"))
            return urljoin("https://www.99acres.com", link["href"]) if link else None

        card_text = safe(lambda: card.get_text(" ", strip=True))
        area_nodes = [node.get_text(" ", strip=True) for node in card.find_all(class_="tupleNew__totolAreaWrap")]
        area_text = " | ".join(area_nodes) if area_nodes else None
        title = safe(lambda: text_for("tupleNew__propertyHeading") or text_for("PseudoTupleRevamp__heading"))
        config = safe(lambda: text_for("configs__configCardsWrap"))
        price = safe(lambda: text_for("tupleNew__priceValWrap"))
        description = safe(lambda: text_for("tupleNew__descText") or text_for("PseudoTupleRevamp__description"))
        seller = safe(lambda: text_for("tupleNew__postedByWrap") or text_for("PseudoTupleRevamp__builderInfo") or text_for("PseudoTupleRevamp__contactSubheading"))
        row = {
            "page_number": page_number,
            "listing_id": safe(lambda: card.get("id")),
            "listing_url": safe(listing_link),
            "title": title,
            "project_or_society_name": safe(lambda: text_for("PseudoTupleRevamp__projectHeading") or text_for("PseudoTupleRevamp__subHeading")),
            "locality": None,
            "address": None,
            "price_or_rent": price,
            "price_period": safe(lambda: ListingParser._capture(price or card_text, r"(per\s*(?:month|month|day|week|year)|/\s*(?:month|mo|day|week|year))")),
            "deposit": safe(lambda: ListingParser._capture(card_text, r"(deposit[^.]*?(?:rent|₹|Rs\.?)[^.]*)")),
            "area_value": safe(lambda: ListingParser._capture(area_text or card_text, r"([\d,]+(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sq\.?\s*m|sqm)")),
            "area_unit": safe(lambda: ListingParser._capture(area_text or card_text, r"((?:sq\.?\s*ft|sqft|sq\.?\s*m|sqm))")),
            "area_type": area_text,
            "price_per_sqft": safe(lambda: text_for("tupleNew__perSqftWrap")),
            "configuration": config,
            "bedrooms": safe(lambda: ListingParser._capture(config or title or card_text, r"(\d+\s*(?:BHK|Bedrooms?))")),
            "bathrooms": safe(lambda: ListingParser._capture(card_text, r"(\d+\s*Bathrooms?)")),
            "balconies": safe(lambda: ListingParser._capture(card_text, r"(\d+\s*Balcon(?:y|ies))")),
            "floor_number": safe(lambda: text_for("tupleNew__floorNum")),
            "total_floors": None,
            "facing": safe(lambda: ListingParser._capture(card_text, r"(North|South|East|West|North-East|North-West|South-East|South-West)\s+Facing")),
            "furnishing": None,
            "property_age": None,
            "possession_or_availability_date": safe(lambda: text_for("tupleNew__possessionBy")),
            "available_for": None,
            "description": description,
            "seller_type": seller,
            "seller_name_if_visible": None,
            "posted_date_or_age": None,
            "rera_details": None,
            "listing_status": None,
            "card_text": card_text,
            "detail_page_text": None,
        }
        return row

    def parse_detail_page(self, html: str) -> dict:
        """Read text and try each detail attribute independently; failures yield None."""
        try:
            soup = BeautifulSoup(html, "lxml")
        except Exception:
            return {key: None for key in self._detail_defaults()}

        def safe(function):
            try:
                value = function()
                return value if value not in ("", []) else None
            except Exception:
                return None

        raw_text = safe(lambda: soup.body.get_text(" ", strip=True) if soup.body else soup.get_text(" ", strip=True))
        result = {key: None for key in self._detail_defaults()}
        result["detail_page_text"] = raw_text
        for field, labels in {
            "price_or_rent": ("Rent", "Price", "Asking Price"),
            "configuration": ("Configuration",),
            "area_type": ("Area", "Super Built-up area", "Built-up area", "Carpet area"),
            "furnishing": ("Furnishing",),
            "available_for": ("Available For",),
            "possession_or_availability_date": ("Available From", "Possession", "Ready to move"),
            "floor_number": ("Floor Number", "Floor"),
            "property_age": ("Property Age",),
            "address": ("Address", "Locality"),
            "posted_date_or_age": ("Posted on", "Posted", "Posting date"),
            "rera_details": ("RERA",),
            "description": ("Description", "About this property"),
        }.items():
            result[field] = safe(lambda labels=labels: self._label_value(soup, labels))

        result["bedrooms"] = safe(lambda: self._capture(raw_text, r"(\d+\s*(?:BHK|Bedrooms?))"))
        result["bathrooms"] = safe(lambda: self._capture(raw_text, r"(\d+\s*Bathrooms?)"))
        result["balconies"] = safe(lambda: self._capture(raw_text, r"(\d+\s*Balcon(?:y|ies))"))
        floor = result.get("floor_number")
        result["total_floors"] = safe(lambda: self._capture(floor or raw_text, r"(?:of\s+)?(\d+)\s+Floors?"))
        result["price_period"] = safe(lambda: self._capture(result.get("price_or_rent") or raw_text, r"(per\s*(?:month|day|week|year)|/\s*(?:month|mo|day|week|year))"))
        result["deposit"] = safe(lambda: self._capture(raw_text, r"(deposit[^.]*?(?:rent|₹|Rs\.?)[^.]*)"))
        result["area_value"] = safe(lambda: self._capture(result.get("area_type") or raw_text, r"([\d,]+(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sq\.?\s*m|sqm)"))
        result["area_unit"] = safe(lambda: self._capture(result.get("area_type") or raw_text, r"((?:sq\.?\s*ft|sqft|sq\.?\s*m|sqm))"))
        result["price_per_sqft"] = safe(lambda: self._capture(raw_text, r"(?:₹|Rs\.?\s*)[\d,]+\s*(?:/|per)\s*(?:sq\.?\s*ft|sqft)"))
        result["facing"] = safe(lambda: self._capture(raw_text, r"(North|South|East|West|North-East|North-West|South-East|South-West)\s+Facing"))
        return result

    @staticmethod
    def _detail_defaults():
        return (
            "price_or_rent", "price_period", "deposit", "area_value", "area_unit", "area_type",
            "price_per_sqft", "configuration", "bedrooms", "bathrooms", "balconies",
            "floor_number", "total_floors", "facing", "furnishing", "property_age",
            "possession_or_availability_date", "available_for", "description", "seller_type",
            "seller_name_if_visible", "posted_date_or_age", "rera_details", "listing_status",
            "locality", "address", "detail_page_text",
        )

    @staticmethod
    def _label_value(soup, labels):
        wanted = {label.lower().rstrip(":") for label in labels}
        for node in soup.find_all(True):
            label = node.get_text(" ", strip=True)
            if len(label) > 100 or label.lower().rstrip(":") not in wanted:
                continue
            sibling = node.find_next_sibling()
            if sibling:
                value = sibling.get_text(" ", strip=True)
                if value and value.lower().rstrip(":") not in wanted:
                    return value
            parent = node.parent
            if parent:
                children = parent.find_all(recursive=False)
                for index, child in enumerate(children):
                    if child.get_text(" ", strip=True).lower().rstrip(":") in wanted and index + 1 < len(children):
                        value = children[index + 1].get_text(" ", strip=True)
                        if value:
                            return value
        return None

    @staticmethod
    def _capture(text, pattern):
        if text:
            match = re.search(pattern, text, re.I)
            return match.group(1) if match else None
        return None
