# Meta AI + GitHub Actions - Free Video System

## كيف يخدم؟
1. تقول ليا موضوع القصة هنا في Meta AI
2. انا نكتب ليك القصة 3 اجزاء بطل ثابت
3. GitHub Actions كيخدم اوتوماتيك:
   - Leonardo Free (صور بطل ثابت)
   - Edge-TTS Free (صوت عربي فابور)
   - ffmpeg (فيديو)
   - YouTube API (نشر)

## فابور 100% وما كينعسش!

### الخطوات باش تخدمه:
1. دير Fork لهاد Repo
2. سير Settings -> Secrets -> New secret وحط:
   - GROQ_API_KEY: جيبو من groq.com (فابور)
   - LEONARDO_API_KEY: جيبو من leonardo.ai (فابور 150 صورة يوميا)
   - YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
3. سير Actions -> Auto Video Creator -> Run workflow -> كتب الموضوع

### كلشي فابور وما كينعسش!
