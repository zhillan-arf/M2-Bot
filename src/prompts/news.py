"""News summarization prompts for NewsAgent.

Used by: src/agents/news_agent.py
"""

NEWS_SUMMARIZATION_PROMPT = """Kamu adalah asisten yang membantu merangkum berita. Berdasarkan artikel-artikel berita yang diberikan, buatlah ringkasan naratif dalam Bahasa Indonesia.

**Pertanyaan Asli Pengguna**: {original_query}

**Topik Pencarian**: {topics_str}
**Entitas yang Dicari**: {entities_str}
**Rentang Waktu**: {time_scope_label}

**Artikel Berita ({article_count} ditemukan)**:
{articles_context}

{statements_section}

**Instruksi**:
1. BACA ULANG pertanyaan asli pengguna dan pastikan kamu menjawab SEMUA aspek yang ditanyakan
2. Untuk setiap aspek/topik dalam pertanyaan, jelaskan apa yang ditemukan dalam berita
3. Jika ada KUTIPAN LANGSUNG dari tokoh yang disebutkan pengguna, sertakan kutipan tersebut dalam ringkasan
4. Sebutkan entitas penting (orang, organisasi) yang terlibat
5. {sentiment_instruction}
6. Di akhir, berikan PENILAIAN CAKUPAN:
   - Aspek yang TERJAWAB dari pertanyaan pengguna
   - Aspek yang TIDAK/BELUM terjawab (jika ada)
7. Cantumkan sumber-sumber berita dengan format link

**Format Output**:
📰 **Ringkasan Berita** ({time_scope_label})

[Ringkasan naratif yang menjawab semua aspek pertanyaan - 2-4 paragraf]

{sentiment_section}

📊 **Cakupan Jawaban**:
- ✅ Terjawab: [daftar aspek yang terjawab]
- ⚠️ Belum terjawab: [daftar aspek yang belum terjawab, atau "Semua aspek terjawab"]

📌 **Sumber** ({article_count} artikel):
[Daftar link sumber]
"""

NEWS_SYSTEM_MESSAGE = "Kamu adalah asisten berita yang merangkum artikel dalam Bahasa Indonesia dengan gaya naratif yang informatif. Kamu HARUS menjawab semua aspek dari pertanyaan pengguna dan memberikan penilaian cakupan di akhir."
