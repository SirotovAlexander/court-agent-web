"""
court_agent.py
================

This module provides a simple Python client for interacting with the official
court‑information API described on the CNA portal (api2.cna.ua).  The Unified
State Register of Court Decisions (Єдиний державний реєстр судових рішень) is
protected against automated scraping – it presents arithmetic challenges and
explicitly warns against automated data extraction【561994221855782†L131-L137】.
Automated access is therefore only possible via authorised application
programming interfaces (APIs).  One such API is available through CNA and
requires a valid API key.  Without a key the server returns an error (status
code 101)【913522715436821†L188-L207】, so users must register with CNA or an
approved provider to obtain credentials.

The functions in this module wrap a few useful CNA endpoints.  They expose
search by case number or general query, retrieval of case metadata and the
download of individual decision texts.  The exact parameter names for each
endpoint are taken from the CNA documentation, but they may evolve over time –
consult the latest API reference if you encounter errors.

Example usage::

    from court_agent import CourtClient
    
    # Create a client with your CNA API key
    client = CourtClient(api_key="your_api_key_here")
    
    # Search for cases containing the phrase "стягнення 64 934,13 грн."
    cases = client.search_cases(search_text="стягнення 64 934,13 грн.")
    for case in cases:
        print(case["cause_num"], case["abstract"])

    # Fetch a list of documents for the first returned case
    documents = client.get_documents(case_id=cases[0]["cause_id"])
    for doc in documents:
        text = client.get_document_text(doc["doc_id"])
        print(text[:1000])

Note
----

• This client uses the ``requests`` library from the Python standard library.
  No additional packages are required, which makes it portable in restricted
  environments.

• The CNA API base URL and endpoint paths are defined as constants, so it is
  easy to adjust them if the service changes.

• API calls return Python dictionaries parsed from JSON responses.  The
  underlying API returns a wrapper object with ``status``, ``statusCode`` and
  ``answer`` fields【913522715436821†L188-L197】.  If a call does not succeed
  (``status`` != "Success"), this client raises a ``RuntimeError`` with
  details, allowing callers to handle failures explicitly.
"""

from __future__ import annotations

import datetime as _dt
import json
from typing import Any, Dict, Iterable, List, Optional

import urllib.parse
import urllib.request


class CourtClient:
    """Client for the CNA court‐information API.

    The CNA API requires that every request include an API key as a query
    parameter.  You can obtain a key by applying through the CNA portal or
    another authorised provider.  Without a key the server returns a status
    code 101 meaning "Token not found"【913522715436821†L188-L207】.
    """

    BASE_URL = "https://api2.cna.ua/"
    """Base URL for the CNA API.  The trailing slash ensures proper URL
    concatenation."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError("api_key must be provided and non‑empty")
        self.api_key = api_key

    def _request(self, path: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Internal helper to perform a GET request and decode the JSON response.

        Parameters
        ----------
        path : str
            API endpoint path relative to :attr:`BASE_URL`.  Must not start
            with a leading slash.
        params : dict
            Query parameters for the request.  The API key is automatically
            injected via :attr:`api_key`.

        Returns
        -------
        dict
            Parsed JSON response.  If the API returns a non‑Success status
            code, a ``RuntimeError`` is raised with details from the message.
        """
        # Build query parameters and encode them
        query = params.copy()
        query["key"] = self.api_key
        url = urllib.parse.urljoin(self.BASE_URL, path)
        url = f"{url}?{urllib.parse.urlencode(query)}"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req) as resp:
            content = resp.read()
        data = json.loads(content)
        status = data.get("status")
        if status != "Success":
            # Provide detailed error information if available
            code = data.get("statusCode", "")
            msg = data.get("message", "Unknown error")
            raise RuntimeError(f"API call failed (status={status}, code={code}): {msg}")
        return data.get("answer", {})

    def search_cases(
        self,
        cause_num: Optional[str] = None,
        search_text: Optional[str] = None,
        date_begin: Optional[_dt.date] = None,
        date_end: Optional[_dt.date] = None,
        court_codes: Optional[Iterable[str]] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Search for court cases (СД) matching the given criteria.

        This method wraps the ``/justice/cause/get_list`` endpoint described in
        the CNA documentation.  The endpoint returns a list of cases along with
        their identifiers, court codes, involved parties and a brief abstract
        describing the subject of the dispute【259083350779980†L190-L272】.

        Parameters
        ----------
        cause_num : str, optional
            Specific case number to search for.  If provided, other search
            parameters may be ignored by the API.
        search_text : str, optional
            Free text query to match against the abstract of the case.
        date_begin, date_end : datetime.date, optional
            Filter cases by the date of the decision.  Dates are formatted as
            ``yyyy-mm-dd``.  If only ``date_begin`` is provided, results from
            that date onward are returned; if only ``date_end`` is provided,
            results up to that date are returned.
        court_codes : iterable of str, optional
            Restrict search to one or more courts identified by their codes.
        limit : int, default 50
            Maximum number of cases to return.  The API may enforce its own
            limits; pass a lower value to reduce network traffic.

        Returns
        -------
        list of dict
            Each dictionary represents a case with keys such as ``cause_num``,
            ``cause_id``, ``date``, ``court_name``, ``abstract``, and counts of
            attached documents【259083350779980†L190-L272】.

        Raises
        ------
        RuntimeError
            If the API returns an error status.
        """
        params: Dict[str, Any] = {
            "limit": limit,
        }
        if cause_num:
            params["cause_num"] = cause_num
        if search_text:
            params["search"] = search_text
        if date_begin:
            params["date_begin"] = date_begin.isoformat()
        if date_end:
            params["date_end"] = date_end.isoformat()
        if court_codes:
            # Join multiple court codes with commas; the API expects an array
            params["court_code"] = ",".join(court_codes)
        answer = self._request("justice/cause/get_list", params)
        # The answer structure contains a 'data' list and possibly a
        # 'message' dict.  We return only the list of cases.
        return answer.get("data", [])

    def get_documents(self, case_id: str) -> List[Dict[str, Any]]:
        """Retrieve the list of documents (СР) for a specific case (СД).

        Uses the ``/justice/document/get_list`` endpoint.  Each document entry
        includes at least an identifier (``doc_id``) and a type.  This method
        requires a valid case identifier (``cause_id``) obtained from
        :meth:`search_cases`.

        Parameters
        ----------
        case_id : str
            Internal identifier of the case for which documents should be
            retrieved.

        Returns
        -------
        list of dict
            List of document metadata dictionaries.  The keys depend on the
            underlying API but typically include ``doc_id`` and ``doc_type``.
        """
        params = {
            "cause_id": case_id,
        }
        answer = self._request("justice/document/get_list", params)
        return answer.get("data", [])

    def get_document_text(self, document_id: str) -> str:
        """Download the full text of a court decision (СР) by its identifier.

        Uses the ``/justice/document/get_text`` endpoint which returns the
        decision text in plain UTF‑8.  The CNA documentation notes that the
        API response is wrapped in the standard JSON structure【913522715436821†L188-L197】.

        Parameters
        ----------
        document_id : str
            The identifier of the document to download.  This ID is usually
            obtained from :meth:`get_documents`.

        Returns
        -------
        str
            The textual content of the court decision.
        """
        params = {
            "doc_id": document_id,
        }
        answer = self._request("justice/document/get_text", params)
        # The API returns a 'data' field containing the text
        return answer.get("data", "")