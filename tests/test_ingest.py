import io
import unittest
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from newscheck.ingest import article_from_html, extract_pdf, extract_url


BODY = "The council publishes the detailed minutes of its monthly meeting for residents who want to review the proposed changes."


def digital_pdf(text):
    out = io.BytesIO()
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    })
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.write(out)
    return out.getvalue()


class IngestionTests(unittest.TestCase):
    def test_article_body_without_navigation(self):
        html = f"<main><nav><p>{'more news ' * 25}</p></nav><article><h1>Local meeting</h1><p>{BODY}</p></article></main>"
        self.assertEqual(article_from_html(html), "Local meeting\n\n" + BODY)

    def test_structured_article_body(self):
        html = '<script type="application/ld+json">{"@graph":[{"articleBody":"' + BODY + ' ' + BODY + '"}]}</script>'
        self.assertEqual(article_from_html(html), BODY + " " + BODY)

    def test_pdf_with_selectable_text(self):
        self.assertEqual(extract_pdf(digital_pdf(BODY)), BODY)

    def test_blank_pdf(self):
        with self.assertRaisesRegex(ValueError, "selectable text"):
            extract_pdf(digital_pdf(""))

    def test_invalid_inputs(self):
        for value in (b"", b"<html>Wrong type</html>"):
            with self.assertRaisesRegex(ValueError, "PDF"):
                extract_pdf(value)
        with self.assertRaisesRegex(ValueError, "public"):
            extract_url("http://127.0.0.1/")
        with self.assertRaisesRegex(ValueError, "complete public article URL"):
            extract_url("read-this-article")

    def test_each_redirect_checks_its_destination(self):
        from unittest.mock import MagicMock
        pool = MagicMock()
        response = pool.urlopen.return_value.__enter__.return_value
        response.status = 302
        response.headers = {"Location": "http://127.0.0.1/"}
        with patch("newscheck.ingest.urllib3.HTTPConnectionPool", return_value=pool):
            with self.assertRaisesRegex(ValueError, "public"):
                extract_url("http://93.184.216.34/story")
        self.assertEqual(pool.urlopen.call_count, 1)


if __name__ == "__main__":
    unittest.main()
