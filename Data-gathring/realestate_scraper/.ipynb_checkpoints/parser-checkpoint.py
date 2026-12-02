import json
import re
from urllib.parse import urlparse
from urllib.parse import urljoin

from bs4 import BeautifulSoup


class ListingParser:
    """Extract listing-card fields and property media URLs from rendered HTML."""

    CARD_SELECTOR = 'div[class*="outerTupleWrap"]'

    @staticmethod
    def discover_total_pages(html: str):
        """Read the result count from pagination text or page links."""
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(" ", strip=True)
        match = re.search(r"Page\s+\d+\s+of\s+(\d+)", text, re.I)
        if match:
            return int(match.group(1))
        page_numbers = []
        for anchor in soup.select("a[href]"):
            match = re.search(r"page[-/](\d+)(?:\D|$)", anchor.get("href", ""), re.I)
            if match:
                page_numbers.append(int(match.group(1)))
        return max(page_numbers) if page_numbers else None

    def parse_page(self, html: str, page_number: int, base_url: str = "https://www.99acres.com") -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select(self.CARD_SELECTOR)
        return [self.parse_card(card, page_number, base_url) for card in cards]

    def parse_card(self, card, page_number: int, base_url: str) -> dict:
        text = card.get_text(" ", strip=True)
        classes = " ".join(card.get("class", []))
        is_project = "PseudoTupleRevamp" in classes or "NEW BOOKING" in text
        link = card.select_one("a.tupleNew__propertyHeading[href], a[href]")
        if is_project:
            link = card.select_one("a[href*='npxid'], a[href]")
        url = urljoin(base_url, link.get("href", "")) if link else ""

        if is_project:
            title_node = card.find(class_="PseudoTupleRevamp__heading")
            title = title_node.get_text(" ", strip=True).replace("NEW BOOKING", "").strip() if title_node else ""
            heading_node = card.find(class_="PseudoTupleRevamp__projectHeading") or card.find(class_="PseudoTupleRevamp__subHeading")
            location, bhk = self._project_heading(heading_node.get_text(" ", strip=True) if heading_node else "")
            price = self._text(card, ("configs__configCardsWrap", "PseudoTupleRevamp__price")) or self._project_price(text)
            area = self._text(card, ("PseudoTupleRevamp__area", "configurationCards__area")) or self._project_area(text)
            price_per_sqft = self._text(card, ("PseudoTupleRevamp__pricePerUnitArea", "tupleNew__perSqftWrap"))
            area_type = self._text(card, ("PseudoTupleRevamp__areaType", "tupleNew__areaType"))
            possession = self._text(card, ("PseudoTupleRevamp__possession", "tupleNew__possessionBy", "ImgItem__m12"))
            posted_by = self._text(card, ("PseudoTupleRevamp__contactSubheading", "tupleNew__pbL2"))
            posted_meta = ""
            builder = posted_by
            property_kind = "project"
        else:
            title_node = card.find(class_="tupleNew__propertyHeading")
            title = title_node.get_text(" ", strip=True) if title_node else ""
            location = title.split(" in ", 1)[1].strip() if " in " in title else ""
            price = self._text(card, ("tupleNew__priceValWrap",))
            price_per_sqft = self._text(card, ("tupleNew__perSqftWrap",))
            area_nodes = card.find_all(class_="tupleNew__totolAreaWrap")
            area = area_nodes[0].get_text(" ", strip=True) if area_nodes else ""
            bhk = area_nodes[1].get_text(" ", strip=True) if len(area_nodes) > 1 else ""
            area_type = self._text(card, ("tupleNew__areaType",))
            possession = self._text(card, ("tupleNew__possessionBy",))
            posted_meta = self._text(card, ("tupleNew__pbL1",))
            posted_by = self._text(card, ("tupleNew__pbL2",))
            builder = ""
            property_kind = "resale"

        description = self._text(card, ("tupleNew__descText", "PseudoTupleRevamp__description"))
        features = self._unique_texts(card, ("tupleNew__unitHighlightTxt", "tupleNew__unitHighlightTxtLast"))
        tags = self._listing_tags(card)
        nearby = self._nearby(card)
        image_urls = self._image_urls(card, base_url)
        gallery_count = self._gallery_count(card)
        video_urls = self._video_urls(card, base_url)
        listing_id = card.get("id", "") or self._listing_id(url)

        return {
            "listing_id": listing_id,
            "type": property_kind,
            "title": title,
            "location": location,
            "price": price,
            "price_lac": self.price_to_lac(price),
            "price_per_sqft": price_per_sqft,
            "bhk": bhk,
            "bhk_num": self.bhk_number(bhk),
            "area": area,
            "area_sqft": self.area_to_sqft(area),
            "area_type": area_type,
            "possession": possession,
            "floor_and_highlights": json.dumps(features, ensure_ascii=False),
            "description": description,
            "rera_registered": any("rera" in tag.lower() for tag in tags),
            "tags": json.dumps(tags, ensure_ascii=False),
            "nearby_locations": json.dumps(nearby, ensure_ascii=False),
            "posted_by_type_and_age": posted_meta,
            "posted_by": posted_by,
            "builder": builder,
            "primary_image_url": image_urls[0] if image_urls else "",
            "image_urls": json.dumps(image_urls, ensure_ascii=False),
            "image_count": len(image_urls),
            "gallery_image_count": gallery_count,
            "video_urls": json.dumps(video_urls, ensure_ascii=False),
            "poster_type": self.poster_type(posted_by or posted_meta),
            "url": url,
            "page": page_number,
            "raw_card_text": text,
            "card_metadata": self._card_metadata(card),
        }

    @staticmethod
    def _card_metadata(card) -> str:
        attrs = {key: value for key, value in card.attrs.items() if key.startswith("data-") or key == "id"}
        raw_payload = attrs.get("data-custominfo")
        if isinstance(raw_payload, str):
            try:
                attrs["data-custominfo"] = json.loads(raw_payload)
            except json.JSONDecodeError:
                pass
        return json.dumps(attrs, ensure_ascii=False)

    @staticmethod
    def _text(card, class_names: tuple[str, ...]) -> str:
        for class_name in class_names:
            element = card.find(class_=class_name)
            if element:
                value = element.get_text(" ", strip=True)
                if value:
                    return value
        return ""

    @staticmethod
    def _project_heading(value: str) -> tuple[str, str]:
        match = re.search(r"([\d,\s]+BHK\s+Flat)\s+in\s+(.+?)(?:,\s*Lucknow)?$", value, re.I)
        if not match:
            return "", ""
        return match.group(2).strip(), match.group(1).strip()

    @staticmethod
    def _project_price(value: str) -> str:
        # Keep all visible configuration prices; useful where each BHK has a different range.
        matches = re.findall(
            r"(?:₹|Rs\.?\s*)\s*[\d,.]+\s*(?:L|Lac|Lakh|Cr|Crore)?\s*(?:-|–|to)\s*[\d,.]+\s*(?:L|Lac|Lakh|Cr|Crore)?|(?:₹|Rs\.?\s*)\s*[\d,.]+\s*(?:L|Lac|Lakh|Cr|Crore)",
            value,
            re.I,
        )
        return " | ".join(dict.fromkeys(m.strip() for m in matches))

    @staticmethod
    def _project_area(value: str) -> str:
        matches = re.findall(r"[\d,]+\s*(?:-|–|to)\s*[\d,]+\s*sqft|[\d,]+\s*sqft", value, re.I)
        return " | ".join(dict.fromkeys(m.strip() for m in matches))

    @staticmethod
    def _unique_texts(card, classes: tuple[str, ...]) -> list[str]:
        values = []
        for class_name in classes:
            for element in card.find_all(class_=class_name):
                value = element.get_text(" ", strip=True)
                if value and not value.startswith("+") and value not in values:
                    values.append(value)
        return values

    @staticmethod
    def _listing_tags(card) -> list[str]:
        tags = []
        for element in card.select("[class*='rera'], [class*='ribbon'], [class*='tag']"):
            value = element.get_text(" ", strip=True)
            if value and len(value) < 100 and value not in tags:
                tags.append(value)
        for image in card.find_all("img"):
            alt = image.get("alt", "").strip()
            if alt and alt not in {"PROPERTY-IMAGE", "Tuple-Images", "Shortlist-Button"} and alt not in tags:
                tags.append(alt)
        return tags

    @staticmethod
    def _nearby(card) -> list[str]:
        items = []
        for element in card.select(
            "[class*='onlyNearby'] [class*='unitHighlightTxt'], "
            "[class*='nearby'] [class*='item'], [class*='nearby'] li"
        ):
            value = element.get_text(" ", strip=True)
            if value and not value.startswith("+") and value not in items:
                items.append(value)
        return items

    @staticmethod
    def _image_urls(card, base_url: str) -> list[str]:
        urls = []
        media_box = card.select_one("[class*='imgWrap']") or card

        def add(value: str, is_property_image: bool = False) -> None:
            if not value:
                return
            value = value.strip()
            if value.startswith("//"):
                value = "https:" + value
            elif value.startswith("/"):
                value = urljoin(base_url, value)
            if not value.startswith(("https://", "http://")):
                return
            parsed = urlparse(value)
            host_is_image_cdn = "imagecdn.99acres.com" in (parsed.hostname or "").lower()
            is_media_path = "/media" in parsed.path.lower()
            non_icon_property_asset = is_property_image and "universalapp" not in value.lower()
            if not (non_icon_property_asset or host_is_image_cdn or is_media_path):
                return
            if value not in urls:
                urls.append(value)

        for image in media_box.find_all("img"):
            alt = image.get("alt", "").upper()
            property_image = alt in {"PROPERTY-IMAGE", "TUPLE-IMAGES"}
            for attr in ("src", "data-src", "data-original", "data-lazy-src"):
                add(image.get(attr, ""), property_image)
            for attr in ("srcset", "data-srcset"):
                for candidate in image.get(attr, "").split(","):
                    add(candidate.strip().split(" ")[0], property_image)

        for source in media_box.find_all("source"):
            for attr in ("src", "srcset"):
                for candidate in source.get(attr, "").split(","):
                    add(candidate.strip().split(" ")[0], True)

        for element in media_box.select("[style]"):
            for value in re.findall(r"url\(['\"]?(.*?)['\"]?\)", element.get("style", ""), re.I):
                add(value, True)
        return urls

    @staticmethod
    def _gallery_count(card):
        value = ListingParser._text(card, ("tupleNew__tupleCOuntTopaz", "tupleNew__tupleCOunt"))
        match = re.search(r"\d+", value)
        return int(match.group(0)) if match else None

    @staticmethod
    def _video_urls(card, base_url: str) -> list[str]:
        urls = []
        media_box = card.select_one("[class*='imgWrap']") or card
        for frame in media_box.find_all(("iframe", "video", "source")):
            value = frame.get("src", "")
            if value:
                url = urljoin(base_url, value)
                if url not in urls:
                    urls.append(url)
        return urls

    @staticmethod
    def _listing_id(url: str) -> str:
        match = re.search(r"(?:spid|npxid)[-/]([A-Za-z0-9]+)", url, re.I)
        return match.group(1) if match else ""

    @staticmethod
    def price_to_lac(value: str):
        """Convert one value or a displayed price range to lakhs."""
        if not value:
            return None
        number = r"\d[\d,]*(?:\.\d+)?"
        unit = r"Cr|Crore|Lac|Lakh|L"
        range_match = re.search(
            rf"(?:₹|Rs\.?\s*)\s*({number})\s*({unit})?\s*(?:-|–|to)\s*({number})\s*({unit})?",
            value,
            re.I,
        )
        if range_match:
            first, first_unit, second, second_unit = range_match.groups()
            first_unit = first_unit or second_unit
            second_unit = second_unit or first_unit
            first_factor = 100 if first_unit and first_unit.lower().startswith("cr") else 1
            second_factor = 100 if second_unit and second_unit.lower().startswith("cr") else 1
            first_value = float(first.replace(",", "")) * first_factor
            second_value = float(second.replace(",", "")) * second_factor
            return round((first_value + second_value) / 2, 1)
        single_match = re.search(rf"(?:₹|Rs\.?\s*)\s*({number})\s*({unit})", value, re.I)
        if not single_match:
            return None
        amount, amount_unit = single_match.groups()
        factor = 100 if amount_unit.lower().startswith("cr") else 1
        return round(float(amount.replace(",", "")) * factor, 1)

    @staticmethod
    def area_to_sqft(value: str):
        """Parse sqft only, preserve decimals, and ignore parenthetical sqm."""
        if not value:
            return None
        primary = re.split(r"\(", value, maxsplit=1)[0]
        numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", primary)
        if not numbers:
            return None
        values = [float(number.replace(",", "")) for number in numbers[:2]]
        return round(sum(values) / len(values))

    @staticmethod
    def bhk_number(value: str):
        match = re.search(r"\b(\d+)\s*BHK\b", value or "", re.I)
        return int(match.group(1)) if match else None

    @staticmethod
    def poster_type(value: str) -> str:
        low = (value or "").lower()
        if "owner" in low:
            return "Owner"
        if "dealer" in low or "agent" in low:
            return "Dealer/Agent"
        if "builder" in low:
            return "Builder"
        return "N/A"
