// script.js
// Функції для взаємодії з API CNA через JavaScript.  Цей файл
// реалізує простий інтерфейс для пошуку судових справ, перегляду списку
// документів у справі та читання тексту конкретного рішення.  Щоб усе
// працювало, потрібен чинний API‑ключ.  Переконайтеся, що служба API
// дозволяє крос‑доменно доступ (CORS).

/**
 * Формує URL запиту до API з урахуванням ключа та параметрів.
 *
 * @param {string} endpoint - шлях ендпоінта (без початкового слеша).
 * @param {Object} params - об'єкт параметрів.
 * @param {string} apiKey - ключ API.
 * @returns {string} Повна адреса для виклику fetch().
 */
function buildUrl(endpoint, params, apiKey) {
  const url = new URL(`https://api2.cna.ua/${endpoint}`);
  params.key = apiKey;
  Object.keys(params).forEach((k) => {
    if (params[k] !== undefined && params[k] !== null && params[k] !== "") {
      url.searchParams.append(k, params[k]);
    }
  });
  return url.toString();
}

/**
 * Виконує GET‑запит до API і повертає розпаковану відповідь.
 * Якщо відповідь має status ≠ Success, генерація помилки.
 *
 * @param {string} endpoint - шлях ендпоінта.
 * @param {Object} params - параметри запиту.
 * @param {string} apiKey - ключ API.
 * @returns {Promise<any>} Дані відповіді.
 */
async function apiGet(endpoint, params, apiKey) {
  const url = buildUrl(endpoint, params, apiKey);
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`HTTP error: ${resp.status}`);
  }
  const data = await resp.json();
  if (data.status !== "Success") {
    throw new Error(
      `API error (${data.statusCode || ""}): ${data.message || "Невідома помилка"}`
    );
  }
  return data.answer;
}

/**
 * Обробка натискання кнопки пошуку.
 */
async function onSearch() {
  const apiKey = document.getElementById("apiKey").value.trim();
  if (!apiKey) {
    alert("Спочатку введіть API ключ");
    return;
  }
  const causeNum = document.getElementById("causeNum").value.trim();
  const searchText = document.getElementById("searchText").value.trim();
  const dateBegin = document.getElementById("dateBegin").value;
  const dateEnd = document.getElementById("dateEnd").value;
  const params = { limit: 20 };
  if (causeNum) params.cause_num = causeNum;
  if (searchText) params.search = searchText;
  if (dateBegin) params.date_begin = dateBegin;
  if (dateEnd) params.date_end = dateEnd;
  // Очистити попередні результати
  document.getElementById("casesList").innerHTML = "";
  document.getElementById("documents").hidden = true;
  document.getElementById("docText").hidden = true;
  try {
    const answer = await apiGet("justice/cause/get_list", params, apiKey);
    const cases = answer.data || [];
    if (cases.length === 0) {
      const li = document.createElement("li");
      li.textContent = "Справа не знайдена";
      document.getElementById("casesList").appendChild(li);
      return;
    }
    cases.forEach((item) => {
      const li = document.createElement("li");
      li.className = "case-item";
      li.textContent = `${item.cause_num} – ${item.abstract}`;
      li.onclick = () => loadDocuments(apiKey, item.cause_id);
      document.getElementById("casesList").appendChild(li);
    });
  } catch (err) {
    alert(err.message);
  }
}

/**
 * Завантажує список документів по справі.
 *
 * @param {string} apiKey - ключ API.
 * @param {string} caseId - ідентифікатор справи.
 */
async function loadDocuments(apiKey, caseId) {
  document.getElementById("docsList").innerHTML = "";
  document.getElementById("documents").hidden = false;
  document.getElementById("docText").hidden = true;
  try {
    const answer = await apiGet("justice/document/get_list", { cause_id: caseId }, apiKey);
    const docs = answer.data || [];
    if (docs.length === 0) {
      const li = document.createElement("li");
      li.textContent = "Документи відсутні";
      document.getElementById("docsList").appendChild(li);
      return;
    }
    docs.forEach((doc) => {
      const li = document.createElement("li");
      li.className = "doc-item";
      li.textContent = `${doc.doc_id} – ${doc.doc_type || "Документ"}`;
      li.onclick = () => loadDocumentText(apiKey, doc.doc_id);
      document.getElementById("docsList").appendChild(li);
    });
  } catch (err) {
    alert(err.message);
  }
}

/**
 * Завантажує та відображає текст конкретного документа.
 *
 * @param {string} apiKey - ключ API.
 * @param {string} docId - ідентифікатор документа.
 */
async function loadDocumentText(apiKey, docId) {
  document.getElementById("docContent").textContent = "Завантаження...";
  document.getElementById("docText").hidden = false;
  try {
    const answer = await apiGet("justice/document/get_text", { doc_id: docId }, apiKey);
    // Відповідь містить поле data з текстом документа
    const text = answer.data || "";
    document.getElementById("docContent").textContent = text;
  } catch (err) {
    alert(err.message);
  }
}

document.getElementById("searchBtn").addEventListener("click", onSearch);