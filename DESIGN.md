# Sahara | Nepal-first technical plan

1. Validate a local FastAPI conversation with SQLite, deterministic fixtures and interchangeable fare/menu adapters.
2. Add optional structured model extraction, multilingual Whisper and signed Meta transport. Test offline with fixtures.
3. Connect a loopback Next simulator, exercise the flow and document deployment boundaries.

## Integration review
No provider below is enabled for commerce. Lack of public evidence does not establish lack of private access.

|Service|Evidence and next gate|
|---|---|
|Foodmandu|[FAQ](https://foodmandu.com/Home/FAQs) and [terms](https://api.foodmandu.com/Home/TermsOfUse) describe customer service. Ask for Nepal partner ordering rights and test credentials. No public ordering sandbox verified.|
|Pathao|[Nepal FAQ](https://pathao.com/np/faqs/) and [parcel service](https://pathao.com/np/parcel/) do not establish third-party food or passenger booking permission. Seek separate agreements and sandbox.|
|Uber|[Rider FAQ](https://developer.uber.com/docs/riders/faq) and [tutorial](https://developer.uber.com/docs/riders/ride-requests/tutorials/api/introduction) describe OAuth and restricted ride requests. Confirm current sandbox eligibility, privileged scope and city coverage before development. No Nepal coverage assumed.|
|Zomato|[Site](https://www.zomato.com/) blocked research access. [Anthropic lists an India ordering connector](https://claude.com/marketplace/plugins/zomato). This does not establish permission for independent WhatsApp access. Terms and sandbox unverified. Obtain written permission and docs.|
|Blinkit|[Terms](https://blinkit.com/terms) govern platform use. No approved consumer ordering interface or sandbox verified. Seek partnership.|
|WhatsApp|[Meta collection](https://www.postman.com/meta/whatsapp-business-platform/overview), [policy](https://business.whatsapp.com/policy), [solution terms](https://www.whatsapp.com/legal/business-solution-terms/). Start with a Meta test sender and verified recipients where available. Requires business portfolio, WABA, registered sender, scoped token and HTTPS subscription. Nepal account eligibility untested.|

Restrict AI to extracting service details. No open chat, model training on customer data or arbitrary tools. Full terms access was limited. Before public use verify current AI-provider restrictions, commerce eligibility, data processing agreements, opt-in, privacy notice and staffed escalation. Only immediate inbound replies within 24 hours here. Outside that window approved templates would be required. No public launch clearance.

SQLite serializes local writes. One open request per sender prevents ambiguous confirmations. Quote snapshots include a unique challenge, total and expiry. Only code can change transaction state. Replace local storage with PostgreSQL row locks and a durable inbox/outbox before multi-instance operation. No live order credentials or payment path.

