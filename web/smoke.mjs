import { chromium } from "playwright-core";
const browser = await chromium.launch({channel:process.env.CHANNEL || "chrome"});
try {
 const page = await browser.newPage({viewport:{width:390,height:844}});
 page.setDefaultTimeout(10000);
 await page.goto("http://127.0.0.1:3000");
 await page.getByText(/दुई प्लेट/).click();
 await page.getByText(/कहाँ पठाउने/).waitFor();
 await page.getByRole("button",{name:"Share test location"}).click();
 await page.locator("aside").getByText(/NPR 505/).waitFor();
 await page.getByText("Confirm simulation").click();
 await page.locator("aside").getByText(/^SIM-/).waitFor();
 await page.getByLabel("Message",{exact:true}).fill("cancel");
 await page.getByRole("button",{name:/Send/}).click();
 await page.locator("aside").getByText("cancelled").waitFor();
 console.log("Nepali order -> location -> confirmation -> cancellation passed");
} finally {await browser.close()}

