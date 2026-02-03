import asyncio
import os
import qrcode
from urllib.parse import quote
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
        if not os.path.exists(self.session_path):
            os.makedirs(self.session_path)

        self.browser = await self.playwright.chromium.launch(
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars",
                "--window-size=1920,1080",
                "--start-maximized",
                "--disable-extensions",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--ignore-certificate-errors",
            ]
        )

        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

        storage_state = os.path.join(self.session_path, "storage_state.json")
        context_options = {
            "viewport": {"width": 1920, "height": 1080},
            "user_agent": user_agent,
        }

        if os.path.exists(storage_state):
            context_options["storage_state"] = storage_state

        self.context = await self.browser.new_context(**context_options)
        self.page = await self.context.new_page()

        await self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en']
            });
            window.chrome = {
                runtime: {}
            };
        """)

        await self.page.goto("https://web.whatsapp.com", wait_until="domcontentloaded", timeout=60000)

        print("Checking WhatsApp status...")
        try:
            await self.page.wait_for_selector('div[data-testid="chat-list"]', timeout=30000)
            print("Already logged in!")
            self.is_ready = True
        except:
            print("Login required.")
            await self.handle_login()

    async def _is_logged_in(self):
        """Check if we're logged into WhatsApp. Returns True if logged in."""
        login_selectors = [
            'div[data-testid="chat-list"]',
            'div[data-testid="conversation-panel-wrapper"]',
            '[data-testid="menu-bar-menu"]',
            'header[data-testid="chatlist-header"]',
            'div[data-testid="default-user"]',
            'span[data-testid="menu"]',
            '#side',  # Main side panel that appears when logged in
        ]

        for sel in login_selectors:
            try:
                element = await self.page.query_selector(sel)
                if element:
                    return True
            except:
                pass
        return False

    async def _has_qr_code(self):
        """Check if QR code is visible. Returns (has_qr, qr_data)."""
        try:
            qr_element = await self.page.query_selector('div[data-ref]')
            if qr_element:
                qr_data = await self.page.get_attribute('div[data-ref]', 'data-ref')
                return True, qr_data
        except:
            pass
        return False, None

    async def _save_qr(self, qr_data):
        """Save QR code as image."""
        qr_image_path = os.path.join(self.session_path, "qrcode.png")
        try:
            qr = qrcode.QRCode(box_size=10, border=4)
            qr.add_data(qr_data)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(qr_image_path)
            print(f"\n*** QR CODE SAVED TO: {os.path.abspath(qr_image_path)} ***")
            print("Open this file with an image viewer and scan with your phone.\n")
            return True
        except Exception as e:
            print(f"Could not save QR code: {e}")
            return False

    async def _click_reload_qr(self):
        """Click the reload QR button if present. Returns True if clicked."""
        reload_selectors = [
            'button[data-testid="qrcode-reload"]',
            '[data-testid="refresh-large"]',
            'span[data-icon="refresh-large"]',
            'div[data-testid="qrcode"] button',
        ]

        for selector in reload_selectors:
            try:
                element = await self.page.query_selector(selector)
                if element:
                    await element.click()
                    await asyncio.sleep(2)
                    return True
            except:
                continue
        return False

    async def handle_login(self):
        print("Waiting for QR code...")
        print("=" * 50)
        print("PLEASE SCAN THE QR CODE WITH YOUR PHONE")
        print("=" * 50)

        # Wait for initial QR code
        try:
            await self.page.wait_for_selector('div[data-ref]', timeout=30000)
        except:
            # Maybe already logged in?
            if await self._is_logged_in():
                print("\n✓ Already logged in!")
                await self.context.storage_state(path=os.path.join(self.session_path, "storage_state.json"))
                self.is_ready = True
                return
            print("Could not find QR code element.")

        # Save initial QR code
        has_qr, last_qr_data = await self._has_qr_code()
        if has_qr and last_qr_data:
            await self._save_qr(last_qr_data)
        else:
            print("\nCould not extract initial QR code data.")

        print("Waiting for you to scan the QR code (3 minutes timeout)...")
        print("QR code will be automatically refreshed if it expires.\n")

        max_wait = 180
        check_interval = 3
        elapsed = 0
        qr_refresh_count = 0

        while elapsed < max_wait:
            await asyncio.sleep(check_interval)
            elapsed += check_interval

            try:
                # FIRST: Check if logged in
                if await self._is_logged_in():
                    print("\n✓ Login successful!")
                    await self.context.storage_state(path=os.path.join(self.session_path, "storage_state.json"))
                    self.is_ready = True
                    return

                # SECOND: Check QR code status
                has_qr, current_qr_data = await self._has_qr_code()

                if has_qr:
                    # QR is visible - check if it changed
                    if current_qr_data and current_qr_data != last_qr_data:
                        print("  QR code updated. Saving new QR...")
                        await self._save_qr(current_qr_data)
                        qr_refresh_count += 1
                        last_qr_data = current_qr_data
                        print(f"  New QR code saved (#{qr_refresh_count})")
                else:
                    # QR not visible - either logged in or expired
                    # Double-check login status
                    await asyncio.sleep(2)
                    if await self._is_logged_in():
                        print("\n✓ Login successful!")
                        await self.context.storage_state(path=os.path.join(self.session_path, "storage_state.json"))
                        self.is_ready = True
                        return

                    # Try to refresh QR
                    print("  QR code not visible. Attempting to refresh...")
                    clicked = await self._click_reload_qr()
                    if clicked:
                        await asyncio.sleep(2)
                        has_qr, new_qr_data = await self._has_qr_code()
                        if has_qr and new_qr_data:
                            await self._save_qr(new_qr_data)
                            qr_refresh_count += 1
                            last_qr_data = new_qr_data
                            print(f"  QR code refreshed (#{qr_refresh_count})")

                # Status update every 15 seconds
                remaining = max_wait - elapsed
                if remaining > 0 and elapsed % 15 == 0:
                    has_qr, _ = await self._has_qr_code()
                    status = "QR visible" if has_qr else "waiting for login"
                    print(f"  Still waiting... ({remaining}s remaining) [{status}]")

            except Exception as e:
                print(f"  Check error: {e}")

        print("\n✗ Login timeout. Please restart the server and try again.")

    async def send_message(self, phone: str, message: str):
        if not self.is_ready:
            raise Exception("Client not ready. Please login first.")

        # Clean phone number: remove non-digits
        phone = "".join(filter(str.isdigit, phone))
        
        # Convert Indonesian format: 08xxx -> 628xxx
        if phone.startswith("0"):
            phone = "62" + phone[1:]
        
        print(f"Sending message to: {phone}")

        encoded_message = quote(message, safe='')
        url = f"https://web.whatsapp.com/send?phone={phone}&text={encoded_message}"
        await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)

        try:
            # Wait for page to load
            await asyncio.sleep(5)

            # Check if phone number is invalid (WhatsApp shows an error popup)
            try:
                invalid_popup = await self.page.query_selector('div[data-testid="popup-contents"]')
                if invalid_popup:
                    popup_text = await invalid_popup.inner_text()
                    print(f"Invalid phone number: {phone} - {popup_text}")
                    return False
            except:
                pass

            # Wait for the message input to be ready (indicates chat loaded)
            try:
                await self.page.wait_for_selector(
                    'div[data-testid="conversation-compose-box-input"], footer div[contenteditable="true"]',
                    timeout=15000
                )
                print("  Chat loaded successfully")
            except:
                print("  Chat did not load - taking screenshot for debug")
                await self.page.screenshot(path=os.path.join(self.session_path, "send_error.png"))
                return False

            # Give a moment for the pre-filled message to appear
            await asyncio.sleep(2)

            # Multiple possible selectors for send button
            send_selectors = [
                'span[data-icon="send"]',
                'button[data-testid="compose-btn-send"]',
                'span[data-testid="send"]',
                '[data-icon="send"]',
                'button[aria-label="Send"]',
            ]

            send_button = None
            for selector in send_selectors:
                try:
                    send_button = await self.page.query_selector(selector)
                    if send_button:
                        print(f"  Found send button with selector: {selector}")
                        break
                except:
                    continue

            if not send_button:
                print(f"Could not find send button for {phone}")
                # Take screenshot for debugging
                await self.page.screenshot(path=os.path.join(self.session_path, "send_error.png"))
                print(f"  Debug screenshot saved to: {os.path.join(self.session_path, 'send_error.png')}")
                return False

            # Click send
            await send_button.click()

            # Wait for the message to be sent (check for sent tick)
            await asyncio.sleep(2)
            print(f"Message sent to {phone}")
            return True
            
        except Exception as e:
            print(f"Failed to send message: {e}")
            try:
                await self.page.screenshot(path=os.path.join(self.session_path, "send_error.png"))
            except:
                pass
            return False

    async def send_image(self, phone: str, image_path: str, caption: str = ""):
        """Send an image with optional caption to a phone number."""
        if not self.is_ready:
            raise Exception("Client not ready. Please login first.")

        if not os.path.exists(image_path):
            print(f"Image not found: {image_path}")
            return False

        phone = "".join(filter(str.isdigit, phone))
        if phone.startswith("0"):
            phone = "62" + phone[1:]
        
        print(f"Sending image to: {phone}")

        url = f"https://web.whatsapp.com/send?phone={phone}"
        await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)

        try:
            await asyncio.sleep(5)

            # Dismiss popups
            for selector in ['div[data-testid="popup-controls"] button', 'button[aria-label="OK"]']:
                try:
                    btn = await self.page.query_selector(selector)
                    if btn:
                        await btn.click()
                        await asyncio.sleep(1)
                except:
                    pass

            # Check invalid number
            try:
                invalid_popup = await self.page.query_selector('div[data-testid="popup-contents"]')
                if invalid_popup:
                    print(f"Invalid phone number: {phone}")
                    return False
            except:
                pass

            # Wait for chat
            try:
                await self.page.wait_for_selector('footer', timeout=10000)
                print("  Chat loaded")
            except:
                print("  Chat did not load")
                return False

            await asyncio.sleep(2)

            # Click attach button
            attach_button = None
            for selector in ['button[aria-label="Attach"]', 'div[data-testid="conversation-clip"]', 'span[data-icon="attach-menu-plus"]']:
                try:
                    attach_button = await self.page.query_selector(selector)
                    if attach_button:
                        print(f"  Found attach: {selector}")
                        break
                except:
                    continue

            if not attach_button:
                print("Could not find attach button")
                return False

            await attach_button.click()
            await asyncio.sleep(2)

            # IMPORTANT: Click on "Photos & videos" option specifically
            print("  Looking for Photos & videos option...")
            
            photo_option_selectors = [
                'button[aria-label="Photos & videos"]',
                'li[data-testid="mi-attach-media"] button',
                'span[data-icon="attach-image"]',
                'input[accept="image/*,video/mp4,video/3gpp,video/quicktime"]',
            ]
            
            photo_input = None
            for selector in photo_option_selectors:
                try:
                    element = await self.page.query_selector(selector)
                    if element:
                        tag_name = await element.evaluate('el => el.tagName.toLowerCase()')
                        if tag_name == 'input':
                            photo_input = element
                            print(f"  Found photo input directly: {selector}")
                        else:
                            # It's a button/option, click it
                            await element.click()
                            print(f"  Clicked photo option: {selector}")
                            await asyncio.sleep(1)
                            # Now find the file input that appeared
                            photo_input = await self.page.query_selector('input[accept="image/*,video/mp4,video/3gpp,video/quicktime"]')
                        break
                except Exception as e:
                    print(f"  Selector {selector} failed: {e}")
                    continue

            # If still no input, try to find the correct one by accept attribute
            if not photo_input:
                print("  Searching all file inputs...")
                all_inputs = await self.page.query_selector_all('input[type="file"]')
                for inp in all_inputs:
                    try:
                        accept = await inp.get_attribute('accept')
                        print(f"    Input accept: {accept}")
                        if accept and 'image' in accept and 'video' in accept:
                            photo_input = inp
                            print(f"  Found photo input by accept attribute")
                            break
                    except:
                        continue

            if not photo_input:
                print("Could not find photo input")
                await self.page.screenshot(path=os.path.join(self.session_path, "attach_error.png"))
                return False

            # Upload image
            print(f"  Uploading: {image_path}")
            await photo_input.set_input_files(image_path)
            
            # Wait for preview to fully load
            await asyncio.sleep(5)

            # Add caption
            if caption:
                print("  Adding caption...")
                caption_selectors = [
                    'div[data-testid="media-caption-input-container"] div[contenteditable="true"]',
                    'div[contenteditable="true"][data-tab="10"]',
                ]
                
                for selector in caption_selectors:
                    try:
                        caption_input = await self.page.query_selector(selector)
                        if caption_input:
                            await caption_input.evaluate('el => { el.focus(); el.click(); }')
                            await asyncio.sleep(0.5)
                            await self.page.keyboard.type(caption)
                            print(f"  Caption added: {caption[:30]}...")
                            break
                    except:
                        continue

            await asyncio.sleep(1)

            # Click send button
            print("  Clicking send...")
            
            send_clicked = False
            
            # Try JavaScript click on send icon
            try:
                await self.page.evaluate('''() => {
                    const sendIcon = document.querySelector('span[data-icon="send"]');
                    if (sendIcon) {
                        sendIcon.parentElement.click();
                        return true;
                    }
                    return false;
                }''')
                print("  Clicked send via JS")
                send_clicked = True
            except Exception as e:
                print(f"  JS click failed: {e}")

            if not send_clicked:
                # Fallback: find and click
                for selector in ['span[data-icon="send"]', 'div[data-testid="send"]']:
                    try:
                        btn = await self.page.query_selector(selector)
                        if btn:
                            await btn.evaluate('el => el.parentElement.click()')
                            send_clicked = True
                            break
                    except:
                        continue

            await asyncio.sleep(4)
            
            print(f"Image sent to {phone}")
            return True

        except Exception as e:
            print(f"Failed to send image: {e}")
            import traceback
            traceback.print_exc()
            try:
                await self.page.screenshot(path=os.path.join(self.session_path, "image_error.png"))
            except:
                pass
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
