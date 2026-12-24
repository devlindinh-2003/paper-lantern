Build a small one-page chat app called "OptiBot". It answers questions from a Gemini File Search store that already exists. Do not create a store and do not upload or delete anything.

Server side, using the @google/genai SDK and the GEMINI_API_KEY secret:

1. List the File Search stores and pick the one whose displayName is "optibot-articles". If there is none, show the error "Store optibot-articles not found. Check that GEMINI_API_KEY is the key that uploaded the articles."
2. For each question call generateContent with the fileSearch tool pointing at that store, and exactly this system instruction (keep the text and line breaks as they are):

You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply.

3. Use the model "gemini-3.8-flash". If it returns error 429 or a 5xx error, try "gemini-3.6-flash", then "gemini-3.5-flash-lite".

Page: a title, a text box pre-filled with "How do I add a YouTube video?", and a Send button. Show the question, the answer with Markdown rendered and links clickable, the model that answered, and under "Files found by search" the title of each grounding chunk, without repeats. Show errors on the page. Keep the design plain.
