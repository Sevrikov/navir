import logging
from mcp.server.fastmcp import FastMCP
import ocr_engine
import os_controller

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("Background_RPA")

mcp = FastMCP("BackgroundWindowRPA")

@mcp.tool()
def bind_to_window(title: str) -> dict:
    """
    Binds the RPA agent to a specific window by a partial or full title.
    Example: bind_to_window('Google Chrome')
    Must be called before scanning or clicking.
    """
    logger.info(f"Tool called: bind_to_window('{title}')")
    return os_controller.bind_window(title)

@mcp.tool()
def scan_window_elements() -> dict:
    """
    Returns a list of text elements from the bound window.
    Coordinates are relative to the top-left corner of the window.
    """
    logger.info("Tool called: scan_window_elements")
    return ocr_engine.get_screen_ocr_data()

@mcp.tool()
def window_click(x: int, y: int) -> dict:
    """
    Performs a background click at X, Y relative to the bound window.
    """
    logger.info(f"Tool called: window_click({x}, {y})")
    return os_controller.perform_background_click(x, y)

@mcp.tool()
def window_type(text: str) -> dict:
    """
    Types text into the bound window in the background.
    """
    logger.info(f"Tool called: window_type('{text}')")
    return os_controller.perform_background_type(text)

@mcp.tool()
def window_scroll(clicks: int) -> dict:
    """
    Scrolls the bound window. Positive clicks scroll up, negative clicks scroll down.
    Example: window_scroll(-3) scrolls down by 3 wheel clicks.
    """
    logger.info(f"Tool called: window_scroll({clicks})")
    return os_controller.perform_background_scroll(clicks)


if __name__ == "__main__":
    logger.info("Starting Background Window RPA MCP Server on stdio...")
    mcp.run(transport='stdio')
