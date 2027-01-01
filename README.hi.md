# डेटा डैशबोर्ड · स्थानीय क्वांट मॉनिटरिंग बोर्ड

<div align="center">
  <div>
    <img alt="Python 3.7+" src="https://img.shields.io/badge/Python-3.7%2B-blue?style=flat-square&logo=python&logoColor=white" />
    <img alt="Backend: FastAPI" src="https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" />
    <img alt="Frontend: ECharts" src="https://img.shields.io/badge/Frontend-ECharts-E43961?style=flat-square" />
    <img alt="Local first" src="https://img.shields.io/badge/Local-First-brightgreen?style=flat-square" />
  </div>
  <div>
    <a href="https://github.com/mingpuwu/quant-dashboard">
      <img alt="GitHub stars" src="https://img.shields.io/github/stars/mingpuwu/quant-dashboard?style=flat-square" />
    </a>
    <a href="https://github.com/mingpuwu/quant-dashboard">
      <img alt="GitHub forks" src="https://img.shields.io/github/forks/mingpuwu/quant-dashboard?style=flat-square" />
    </a>
  </div>
  <br>
  <div>
    <img src="docs/logo.svg" width="520" alt="Quant Dashboard" />
  </div>
  <br>
  <div>
    <a href="README.md">简体中文</a> · <a href="README.en.md">English</a> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <b>हिन्दी</b> · <a href="README.it.md">Italiano</a>
  </div>
</div>

अपने कंप्यूटर पर चलने वाला शेयर बाज़ार डेटा डैशबोर्ड। ब्राउज़र खोलकर कोटेशन, बाज़ार का मूड, "नेशनल टीम" की होल्डिंग, मैक्रो डेटा, स्मॉल-कैप मूवमेंट, फ़ैक्टर चेकअप, बैकटेस्ट परिणाम आदि देखें। आप वेब पेज पर सीधे Python रणनीति लिखकर बैकटेस्ट भी कर सकते हैं।

सारा डेटा स्थानीय फ़ाइलों में सेव होता है। किसी अकाउंट या क्लाउड सेवा की ज़रूरत नहीं है।

> यह प्रोजेक्ट केवल व्यक्तिगत सीखने और शोध के लिए है, निवेश सलाह नहीं है।

## विषय-सूची

- [इंटरफ़ेस की झलक](#इंटरफ़ेस-की-झलक)
- [विशेषताएँ](#विशेषताएँ)
- [पेज सूची](#पेज-सूची)
- [त्वरित शुरुआत](#त्वरित-शुरुआत)
- [डेटा सिंक](#डेटा-सिंक)
- [फ़ैक्टर चेकअप](#फ़ैक्टर-चेकअप)
- [क्वांट बैकटेस्ट](#क्वांट-बैकटेस्ट)
- [रणनीति बैकटेस्ट (JoinQuant शैली)](#रणनीति-बैकटेस्ट-joinquant-शैली)
- [डेमो पोर्टफ़ोलियो](#डेमो-पोर्टफ़ोलियो)
- [सामान्य प्रश्न](#सामान्य-प्रश्न)
- [तकनीक और गोपनीयता](#तकनीक-और-गोपनीयता)
- [अस्वीकरण](#अस्वीकरण)

## इंटरफ़ेस की झलक

स्क्रीनशॉट में कोटेशन और बैकटेस्ट परिणाम केवल उदाहरण हैं। वास्तविक डेटा आपके स्थानीय सिंक पर निर्भर करता है।

### बाज़ार अवलोकन
CSI 1000 दैनिक K-line, CSI 300 / CSI 500 से तुलना और स्टाइल ETF का पूंजी प्रवाह।

![बाज़ार अवलोकन](docs/screenshots/01-home.png)

### स्मॉल-कैप मूवमेंट
छोटी मार्केट कैप वाले शेयर छानता है और मॉडल द्वारा भविष्यवाणी किए गए उम्मीदवारों के विवरण दिखाता है।

![स्मॉल-कैप मूवमेंट](docs/screenshots/02-smallcap.png)

### फ़ैक्टर चेकअप
हर उम्मीदवार शेयर की तकनीकी जांच और वैकल्पिक AI सारांश।

![फ़ैक्टर चेकअप](docs/screenshots/03-factor.png)

### क्वांट बैकटेस्ट
अलग-अलग नियमों और महीनों में स्मॉल-कैप रणनीतियों के परिणाम और इक्विटी कर्व दिखाता है।

![क्वांट बैकटेस्ट](docs/screenshots/04-backtest.png)

### रणनीति बैकटेस्ट (JoinQuant शैली)
बाईं ओर Python रणनीति लिखें, चलाएँ दबाएँ और दाईं ओर मेट्रिक्स, इक्विटी कर्व, ड्रॉडाउन, ट्रेड और लॉग देखें।

![रणनीति बैकटेस्ट](docs/screenshots/05-strategy.png)

### मोबाइल व्यू
पेज संकरी स्क्रीन पर भी ठीक दिखते हैं। उसी Wi-Fi पर फ़ोन ब्राउज़र से डैशबोर्ड खोल सकते हैं।

<img src="docs/screenshots/06-mobile.png" width="280" alt="मोबाइल व्यू" />

## विशेषताएँ

- CSI 1000 दैनिक K-line, CSI 300 / CSI 500 और स्टाइल ETF पूंजी प्रवाह
- बाज़ार का मूड, नेशनल टीम की ETF होल्डिंग, चीन/अमेरिका बबल संकेतक, वैश्विक ब्याज दर और महंगाई
- स्मॉल-कैप मूवमेंट यूनिवर्स और उम्मीदवारों का विवरण
- उम्मीदवारों की 7-आयामी तकनीकी जांच + वैकल्पिक LLM AI सारांश
- स्मॉल-कैप मूवमेंट रणनीतियों के कई बैकटेस्ट परिणाम
- ब्राउज़र में Python रणनीति लिखकर स्थानीय डेटा से बैकटेस्ट
- स्थानीय डेमो पोर्टफ़ोलियो (संपादन और सेव संभव)

## पेज सूची

| पेज | URL | सामग्री |
|-----|-----|--------|
| बाज़ार | `/` | CSI 1000 दैनिक K-line, मूविंग एवरेज, स्टाइल फ्लो (ETF प्रॉक्सी) |
| मूड | `/sentiment.html` | अपर/लोअर लिमिट, टर्नओवर, मार्जिन आदि |
| नेशनल टीम | `/national.html` | नेशनल टीम ETF होल्डिंग में बदलाव |
| वैश्विक सूचकांक | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| बबल | `/bubble.html` | चीन/अमेरिका बबल संकेतक |
| ब्याज दर और महंगाई | `/macro.html` | वैश्विक मैक्रो ब्याज दर व महंगाई संकेतक |
| स्मॉल-कैप मूवमेंट | `/smallcap.html` | स्मॉल-कैप मूवमेंट और उम्मीदवार सिग्नल |
| फ़ैक्टर चेकअप | `/factor.html` | 7-आयामी तकनीकी जांच + AI सारांश |
| क्वांट बैकटेस्ट | `/backtest.html` | स्मॉल-कैप मूवमेंट रणनीतियों की तुलना |
| रणनीति बैकटेस्ट | `/strategy.html` | JoinQuant शैली Python एडिटर और स्थानीय बैकटेस्ट |
| पोर्टफ़ोलियो | `/portfolio.html` | मल्टी-चैनल डेमो पोर्टफ़ोलियो (स्थानीय JSON, संपादन योग्य) |

## त्वरित शुरुआत

आवश्यकता: Python 3.7+ (फ़ैक्टर चेकअप कर्नेल के लिए Python 3.10+ चाहिए)।

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Windows पर `start.bat` पर डबल क्लिक भी कर सकते हैं। ब्राउज़र में खोलें:

- होम: <http://127.0.0.1:8765/>
- रणनीति बैकटेस्ट: <http://127.0.0.1:8765/strategy.html>

> HTML फ़ाइलें सीधे `file://` से न खोलें, स्थानीय सर्वर से खोलें।

फ़ोन के लिए: उसी Wi-Fi से जुड़ें और स्टार्ट लॉग में दिख रहे LAN पते को ब्राउज़र में खोलें। पहली बार Windows फ़ायरवॉल पूछे तो "निजी नेटवर्क" की अनुमति दें।

## डेटा सिंक

किसी भी पेज के ऊपर दाएँ "डेटा सिंक" बटन से पूरा डैशबोर्ड अपडेट होता है। इसमें बाज़ार दैनिक डेटा, स्टाइल फ्लो, मूड, नेशनल टीम, वैश्विक सूचकांक, बबल, ब्याज दर-महंगाई, स्मॉल-कैप मूवमेंट और फ़ैक्टर चेकअप शामिल हैं। कोई स्रोत फेल हो तो भी बाकी मॉड्यूल चलते रहते हैं और उनका आख़िरी डेटा सुरक्षित रहता है।

> कुछ स्रोतों के लिए स्थानीय Futu OpenD चालू होना चाहिए (डिफ़ॉल्ट `127.0.0.1:11111`)। OpenD बंद होने पर वे मॉड्यूल त्रुटि दिखाते हैं, लेकिन बाकी डेटा सामान्य रूप से दिखता रहता है।

अलग स्क्रिप्ट:

```bash
python backend/fetch_csi2000.py      # इंडेक्स दैनिक K-line
python backend/fetch_style_flow.py   # स्टाइल ETF पूंजी प्रवाह
```

## फ़ैक्टर चेकअप

पेज: <http://127.0.0.1:8765/factor.html>

स्मॉल-कैप मूवमेंट के हर उम्मीदवार शेयर की सात तकनीकी आयामों में जांच करता है: ट्रेंड संरचना, वोलैटिलिटी संकुचन, ट्रेंड शक्ति, ओवरबॉट/ओवरसोल्ड, वॉल्यूम-प्राइस संबंध, स्थिति जोखिम और वोलैटिलिटी रेंज। गणना कर्नेल [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis) से है।

थर्ड-पार्टी कर्नेल को डैशबोर्ड से एक स्तर ऊपर `vendor/daily_stock_analysis` में रखें:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

कर्नेल `pydantic v2` पर निर्भर है, इसलिए Python 3.10+ ज़रूरी है। मैन्युअली तय करें:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

डेटा बनाएँ:

```bash
python fetch_factor_panel.py                # डिफ़ॉल्ट रूप से शीर्ष 20 उम्मीदवार
python fetch_factor_panel.py --top 5        # संख्या तय करें
python fetch_factor_panel.py --no-refresh   # केवल स्थानीय कैश
```

AI सारांश: पेज हेडर के "AI配置" में Base URL / Model / API Key भरें। सेटिंग `backend/ai_config.json` में सेव होती है (gitignore में, अपलोड नहीं होती)। AI परिणाम `backend/data/factor_ai_review.json` में कैश होते हैं।

## क्वांट बैकटेस्ट

पेज: <http://127.0.0.1:8765/backtest.html>

स्थानीय रूप से बने स्मॉल-कैप मूवमेंट रणनीतियों के बैकटेस्ट परिणाम दिखाता है: अक्टूबर का कई-नियम परीक्षण, मासिक रोलिंग आउट-ऑफ-सैंपल, रेजीम गेट ग्रिड और क्रॉस-मार्केट मूविंग एवरेज टाइमिंग। बैकटेस्ट स्क्रिप्ट समय लेती हैं और ऑटो-सिंक में शामिल नहीं हैं।

लागत मान्यताएँ: कमीशन 0.025% (न्यूनतम 5 CNY), बिक्री पर स्टांप ड्यूटी 0.05%, ट्रांसफ़र शुल्क 0.001% दोनों तरफ़, स्लिपेज 0.05% दोनों तरफ़; T+1, एक-तरफ़ा अपर लिमिट पर खरीद नहीं और लोअर लिमिट पर बिक्री नहीं।

## रणनीति बैकटेस्ट (JoinQuant शैली)

पेज: <http://127.0.0.1:8765/strategy.html>

ब्राउज़र में Python रणनीति लिखें और स्थानीय दैनिक डेटा से बैकटेस्ट करें (`backend/strategy_engine.py` + `backend/strategy_runner.py`, हर रन के लिए अलग सबप्रोसेस, 120 सेकंड टाइमआउट)।

- कॉलबैक: `initialize`, `before_trading_start`, `handle_data`, `after_trading_end`
- ऑर्डर: `order` / `order_value` / `order_target` / `order_target_value` / `order_target_percent`
- डेटा: `attribute_history`, `get_history`, `get_price`, `get_all_securities`, `set_benchmark`
- नियम: 100 शेयर का लॉट, T+1, अपर/लोअर लिमिट या ट्रेडिंग रोक पर निष्पादन नहीं; बंद होने के बाद के ऑर्डर अगली ओपनिंग पर निष्पादित (स्लिपेज सहित)
- रन इतिहास `backend/data/strategy_runs.json` में (gitignore)
- रणनीति कोड सीधे स्थानीय Python सबप्रोसेस में चलता है (सैंडबॉक्स नहीं); केवल भरोसेमंद कोड चलाएँ

## डेमो पोर्टफ़ोलियो

पोर्टफ़ोलियो पेज `backend/data/portfolio_demo.json` पढ़ता है। यह डेमो डेटा है, असली होल्डिंग नहीं। फ़ाइल संपादित करें या पेज में बदलकर सेव करें।

## सामान्य प्रश्न

- **सिंक फेल हो रहा है?** अक्सर Futu OpenD चालू नहीं होता। बाकी मॉड्यूल अपडेट होते रहते हैं; OpenD चलाकर फिर सिंक करें।
- **फ़ैक्टर चेकअप को Python 3.10+ क्यों चाहिए?** कर्नेल `pydantic v2` पर निर्भर है; 3.10+ इंटरप्रेटर तय करें।
- **API Key और रन इतिहास अपलोड होते हैं?** नहीं। `ai_config.json`, `factor_ai_review.json`, `strategy_runs.json` सभी `.gitignore` में हैं।
- **HTML सीधे खोल सकते हैं?** नहीं; पहले स्थानीय सर्वर चलाएँ।

## तकनीक और गोपनीयता

- बैकएंड: Python + FastAPI + Uvicorn; डेटा स्क्रिप्ट pandas / numpy / requests
- फ्रंटएंड: HTML5 + CSS3 + वैनिला JavaScript + ECharts
- केवल स्थानीय (अपलोड नहीं): `backend/ai_config.json`, `backend/data/factor_ai_review.json`, `backend/data/strategy_runs.json`, `backend/Kronos/`, `backend/data/factor_research/`

## अस्वीकरण

यह प्रोजेक्ट केवल व्यक्तिगत सीखने, शोध और स्थानीय डेटा प्रदर्शन के लिए है। सभी कोटेशन, बैकटेस्ट और AI आउटपुट ऐतिहासिक डेटा या सिम्युलेशन धारणाओं पर आधारित हैं और निवेश सलाह नहीं हैं। उपयोग की ज़िम्मेदारी उपयोगकर्ता की है।
