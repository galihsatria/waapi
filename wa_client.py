import asyncio
import os
import qrcode
from playwright.async_api import async_playwright
from dotenv import load_dotenv

load_dotenv()

class WhatsAppClient:
    def __init__(self, session_path="session_data"):
        self.session_path = session_path
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.is_ready = False

    async def init(self):
        self.playwright = await async_playwright().start()
        # Ensure session directory exists
        if not os.path.exists(self.session_path):
            os.makedirs(self.session_path)
            
        # Launch browser
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        
        # Load storage state if it exists
        storage_state = os.path.join(self.session_path, "storage_state.json")
        if os.path.exists(storage_state):
            self.context = await self.browser.new_context(storage_state=storage_state)
        else:
            self.context = await self.browser.new_context()

        self.page = await self.context.new_page()
        # Set a common user agent to avoid being blocked
        await self.page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })

        await self.page.goto("https://web.whatsapp.com")
        
        # Wait for either the main app or the login screen
        print("Checking WhatsApp status...")
        try:
            # Wait for main app interface
            await self.page.wait_for_selector('div[data-testid="chat-list"]', timeout=30000)
            print("Already logged in!")
            self.is_ready = True
        except:
            print("Login required.")
            await self.handle_login()

    async def handle_login(self):
        print("Waiting for QR code...")
        
        # We need to extract the QR code data string.
        # WhatsApp Web often stores the QR data in a 'data-ref' attribute of its container.
        # It's usually inside a div that contains the canvas.
        
        qr_retry = 0
        max_retry = 10
        
        while qr_retry < max_retry:
            try:
                # Wait for the QR container
                qr_container_selector = 'div[data-ref]'
                await self.page.wait_for_selector(qr_container_selector, timeout=20000)
                
                # Get the data-ref attribute
                qr_data = await self.page.get_attribute(qr_container_selector, 'data-ref')
                
                if qr_data:
                    print("\n--- WHATSAPP LOGIN QR CODE ---")
                    qr = qrcode.QRCode()
                    qr.add_data(qr_data)
                    qr.print_ascii(invert=True)
                    print("------------------------------\n")
                    print("Scan this QR code with your WhatsApp app.")
                    
                    # Wait for login to complete
                    try:
                        await self.page.wait_for_selector('div[data-testid="chat-list"]', timeout=60000)
                        print("Login successful!")
                        # Save the state
                        await self.context.storage_state(path=os.path.join(self.session_path, "storage_state.json"))
                        self.is_ready = True
                        return
                    except:
                        print("Timeout waiting for login. QR might have expired. Retrying...")
                        qr_retry += 1
                else:
                    await asyncio.sleep(2)
                    qr_retry += 1
            except Exception as e:
                print(f"Error getting QR code: {e}")
                await asyncio.sleep(2)
                qr_retry += 1
        
        print("Failed to login after multiple attempts.")

    async def send_message(self, phone: str, message: str):
        if not self.is_ready:
            raise Exception("Client not ready. Please login first.")

        # Reformat phone number: must be numbers only
        phone = "".join(filter(str.isdigit, phone))
        
        # WhatsApp web URL for direct chat
        url = f"https://web.whatsapp.com/send?phone={phone}&text={message}"
        await self.page.goto(url)
        
        try:
            # Wait for the send button to appear
            # The send button has data-testid="compose-btn-send"
            send_button_selector = 'span[data-testid="send"]'
            await self.page.wait_for_selector(send_button_selector, timeout=20000)
            
            # Click send
            await self.page.click(send_button_selector)
            
            # Optionally wait for the message to be sent (check for clock icon disappearing)
            await asyncio.sleep(2) 
            print(f"Message sent to {phone}")
            return True
        except Exception as e:
            print(f"Failed to send message: {e}")
            return False

    async def close(self):
        try:
            if self.browser:
                await self.browser.close()
        except Exception as e:
            print(f"Error closing browser: {e}")
        try:
            if self.playwright:
                await self.playwright.stop()
        except Exception as e:
            print(f"Error stopping playwright: {e}")
