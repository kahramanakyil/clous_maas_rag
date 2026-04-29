# Clous-RAG: Huawei Cloud MaaS Technical Demo 🚀

![Huawei Cloud MaaS](https://img.shields.io/badge/Demo-Huawei%20Cloud%20MaaS-red?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-POC%20/%20Demo-orange?style=for-the-badge)

> [!IMPORTANT]
> **Not:** Bu proje, Huawei Cloud ModelArts MaaS (Model as a Service) yeteneklerini ve RAG (Retrieval-Augmented Generation) mimarisini sergilemek amacıyla hazırlanmış bir **teknik demo** çalışmasıdır. Kurumsal bir çözüm prototipi olup, doğrudan üretim (production) ortamlarında kullanılmamalıdır.

## 🌟 Proje Vizyonu

Huawei Cloud partneri **Clous** olarak hazırladığımız bu çalışma; Huawei ModelArts MaaS altyapısının esnekliğini ve gücünü, modern bir RAG akışı üzerinden göstermeyi hedefler. Temel odak noktamız, bulut tabanlı dil modellerini (DeepSeek, GLM vb.) kullanırken kurumsal verilerin gizliliğini korumaya yönelik hibrit bir yaklaşım sunmaktır.

Bu demo kapsamında; yerelde çalışan PII (Kişisel Veri) maskeleme katmanları, vektör tabanlı arama ve otonom ajanların Huawei MaaS modelleri ile nasıl entegre edilebileceği simüle edilmiştir.

Standart bir chatbot'un ötesine geçerek; metinler arasındaki ilişkileri anlayan **Knowledge Graph (Bilgi Grafiği)** destekli hibrit arama motorumuz ve maliyetleri optimize eden **Otonom Yönlendirici (Agentic Router)** yapımız ile yeni nesil bir kurumsal yapay zeka deneyimi inşa ediyoruz.

---

## ✨ Öne Çıkan Özellikler

### 🛡️ 1. Kurumsal Veri Güvenliği (Zero-Data Leakage)
Dokümanlar sisteme yüklendiğinde, paralel çalışan bir analiz hattı (Pipeline) metinlerdeki kişisel veya hassas verileri (PII) anında tespit eder ve maskeler. Huawei MaaS'a ve vektör veritabanına sadece **anonimleştirilmiş veriler** gider. Yanıt geri döndüğünde, sistemimiz maskeli verileri canlı (streaming) olarak yakalar ve kullanıcının yetkisine göre orijinal haline (Deanonymization) çevirir. 

### 🧠 2. Hybrid RAG (Vector + Knowledge Graph)
Sistem sadece metin benzerliğine bakmaz. Yüklenen dokümanlardan otonom olarak varlıklar (entities) çıkarılır ve **Kuzu Graph Database** üzerinde bir Bilgi Grafiği oluşturulur. Bu sayede sadece metinleri değil, veriler arasındaki "ilişkileri" de öğrenen hibrit bir mimari sunar.

### 🧭 3. Maliyet Odaklı Akıllı Yönlendirme (Cost-Aware Agentic Routing)
Her soru için en pahalı modeli kullanmak kurumsal ölçekte büyük maliyetler yaratır. Altyapımızdaki 'Yönlendirici Agent', sorunun karmaşıklığına ve doküman boyutuna otonom olarak karar verir:
- **Basit sorular için:** Hızlı ve maliyet etkin `DeepSeek-v4-flash`
- **Karmaşık sorular için:** Yüksek reasoning (düşünme) yeteneğine sahip `DeepSeek-v3.2`

### 📊 4. Tam Gözlemlenebilirlik (Observability)
Huawei Cloud'un sunduğu altyapı sayesinde her bir sorgunun; kullanılan token sayısı, API maliyeti (USD) ve gecikme süresi (Latency) anlık olarak UI üzerinde takip edilebilir.

---

## 🏗️ Teknoloji Yığını

- **Backend Framework:** Flask & Python
- **LLM Provider:** Huawei ModelArts MaaS (DeepSeek Modelleri)
- **Veritabanları:** 
  - Vektör Arama (Vector Search)
  - Kuzu Graph Database (Knowledge Graph)
- **Güvenlik:** Özel geliştirilmiş Anonymization & Deanonymization motoru
- **Asenkron İşlem:** ThreadPoolExecutor ile Paralel Pipeline Mimarisi

---

## 🚀 Otonom Çoklu Ajan Mimarisi (Multi-Agent Workflow)

Sistemimiz artık tekil bir sorgu-cevap yapısının ötesinde, kendi kendine organize olabilen otonom bir "Agent Ekibi" tarafından yönetilmektedir. Bir soru sorduğunuzda aşağıdaki mimari akış saniyeler içinde gerçekleşir:

### ⚙️ Adım Adım Mimari Akış (Sıfır Veri Sızıntısı Garantisi)

👤 **1. Kullanıcı Sorgusu** (Örn: "Ali'nin maaş politikası nedir?")
⬇
🛡️ **2. Security Agent** (Lokal)
*Görevi: Gelen metindeki kişisel verileri (PII) tespit edip maskelemek (Anonymization).*
⬇
*...Güvenli Sorgu: "[PERSON_1]'in maaş politikası nedir?"...*
⬇
🔍 **3. Researcher Agent** (Lokal)
*Görevi: Kurum içi Vektör DB'den belgeleri ve Kuzu Graph DB'den varlık ilişkilerini toplamak.*
⬇
*...Bulunan Bağlam ve İlişkiler (Context)...*
⬇
🧠 **4. Analyst (Synthesizer) Agent** (Lokal)
*Görevi: Araştırmacıdan gelen bilgileri sentezleyerek soruyu Huawei Cloud'a şifreli ve maskeli olarak göndermek.*
⬇
*...Maskeli API İsteği (Lokal Ağdan Çıkış)...*
⬇
☁️ **5. Huawei Cloud MaaS - DeepSeek v3.2** (Bulut)
*Görevi: Dev dil modelinin akıl yürütme (reasoning) yeteneği ile cevabı kurgulamak.*
⬇
*...Maskeli Yanıt Akışı...*
⬇
🔐 **6. Deanonymization Motoru** (Lokal)
*Görevi: Dönen yanıttaki maskeleri yetkiye göre orijinal (Örn: Ali) verilere çevirmek.*
⬇
💻 **7. Ekrana Çıktı (Web Arayüzü)**

- **Security Agent:** Prompt injection ve güvenlik tehditlerini anlık filtreler. PII (Kişisel Veri) ihlallerini yakalar ve anonimleştirir.
- **Researcher Agent:** Kurumsal verilerde eşzamanlı olarak hem RAG (Vektör) hem de Bilgi Grafiği (Graph) sorguları atıp bağlamı derinlemesine araştırır.
- **Analyst (Synthesizer) Agent:** Huawei MaaS'ın yüksek "Reasoning" (akıl yürütme) yeteneğini kullanarak tüm araştırmayı kurumsal dilde harmanlayan ve karar destek hizmeti sunan nihai ajandır.

Bu mimari sayesinde Huawei Cloud MaaS'ın zekası, lokal veri güvenliğinden **hiçbir taviz verilmeden** kurumsal iş akışlarına otonom olarak entegre edilmiş olur.
