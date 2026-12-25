Build a small one-page chat app called "OptiBot". It answers questions from a Gemini File Search store that already exists. Do not create a store and do not upload or delete anything.

Server side, using the @google/genai SDK and the GEMINI_API_KEY secret:

1. List the File Search stores and pick the one whose displayName is "optibot-articles". If there is none, show the error "Store optibot-articles not found. Check that GEMINI_API_KEY is the key that uploaded the articles."
2. For each question call generateContent with the fileSearch tool pointing at that store, and exactly this system instruction (keep the text and line breaks as they are):

You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply.

3. Use the model "gemini-3.8-flash". If it returns error 429 or a 5xx error, takes more than 30 seconds, or fails with a network error ("fetch failed"), try "gemini-3.6-flash", then "gemini-3.5-flash-lite". If all three fail, show "Gemini can't answer right now. Please try again in a few minutes."
4. If the answer does not contain "Article URL:", take the grounding chunks that the grounding supports used, find "Article URL: <url>" anywhere in each chunk's text (it can be one long line), remove repeats, and append up to 3 "Article URL: <url>" lines, each in its own paragraph.

Page: make it look like a polished support chat widget. A centered chat window (about 720px wide, nearly full height, rounded corners, soft shadow) on a light grey background. A header with a teal-green gradient, a round robot avatar, the title "OptiBot" and the subtitle "Customer support assistant". The chat starts with a greeting bubble: "Hi, I'm OptiBot. Ask me anything about OptiSigns." The user's messages are teal bubbles on the right, and the answers are light grey bubbles on the left with the avatar, with Markdown rendered and links clickable. Under each answer, in small grey text, show the model that answered and under "Files found by search" the title of each grounding chunk, without repeats. Show a typing indicator while waiting, and show errors in the chat. The input stays at the bottom with a round send button, is pre-filled with "How do I add a YouTube video?", and Enter sends. Scroll the message area, not the page.
