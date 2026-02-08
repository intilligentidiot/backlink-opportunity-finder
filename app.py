"""
Backlink Opportunity Finder - Main GUI Application
A CustomTkinter desktop app for discovering SEO backlink opportunities.
100% FREE - No paid APIs required.
"""

import os
import sys
import queue
import logging
import webbrowser
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
from tkinter import filedialog, messagebox
import tkinter as tk

import customtkinter as ctk

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from footprints import (
    generate_queries, get_google_search_url,
    CATEGORY_NAMES, COUNTRY_NAMES, get_category_keys, get_country_keys
)
from search_providers import SearchEngine, apply_delay
from verifier import verify_urls_batch, merge_verification_results
from cache import get_cached_results, cache_results, clear_expired_cache, init_database
from utils import apply_url_limits, parse_urls_from_text, create_result_entry, deduplicate_urls
from exporter import export_to_csv, import_urls_from_file

# Setup logging
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / "app.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Application constants
APP_NAME = "Backlink Opportunity Finder"
APP_VERSION = "1.0.0"
MAX_QUERIES = 10
MAX_RESULTS_PER_QUERY = 40
MAX_TOTAL_URLS = 200
MAX_PER_DOMAIN = 3

# CustomTkinter appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class BacklinkFinderApp(ctk.CTk):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("1400x800")
        self.minsize(1200, 700)
        
        # State variables
        self.results: List[Dict[str, Any]] = []
        self.is_searching = False
        self.stop_requested = False
        self.message_queue = queue.Queue()
        self.search_engine = SearchEngine()
        
        # Initialize database
        init_database()
        clear_expired_cache()
        
        # Build UI
        self._create_widgets()
        self._bind_events()
        
        # Start message processor
        self._process_messages()
        
        logger.info(f"{APP_NAME} v{APP_VERSION} started")
    
    def _create_widgets(self):
        """Create all UI widgets."""
        # Configure grid
        self.grid_columnconfigure(0, weight=0, minsize=280)  # Left panel
        self.grid_columnconfigure(1, weight=1)  # Center panel
        self.grid_columnconfigure(2, weight=0, minsize=300)  # Right panel
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        
        # Create panels
        self._create_left_panel()
        self._create_center_panel()
        self._create_right_panel()
        self._create_bottom_panel()
    
    def _create_left_panel(self):
        """Create the left input panel."""
        left_frame = ctk.CTkFrame(self, corner_radius=10)
        left_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        left_frame.grid_columnconfigure(0, weight=1)
        
        # Title
        title_label = ctk.CTkLabel(left_frame, text="Search Settings", font=ctk.CTkFont(size=18, weight="bold"))
        title_label.grid(row=0, column=0, padx=15, pady=(15, 10))
        
        # Keyword input
        kw_label = ctk.CTkLabel(left_frame, text="Primary Keyword *", anchor="w")
        kw_label.grid(row=1, column=0, padx=15, pady=(10, 0), sticky="w")
        
        self.keyword_entry = ctk.CTkEntry(left_frame, placeholder_text="e.g., dental, real estate")
        self.keyword_entry.grid(row=2, column=0, padx=15, pady=5, sticky="ew")
        
        # Industry input
        ind_label = ctk.CTkLabel(left_frame, text="Industry (Optional)", anchor="w")
        ind_label.grid(row=3, column=0, padx=15, pady=(10, 0), sticky="w")
        
        self.industry_entry = ctk.CTkEntry(left_frame, placeholder_text="e.g., healthcare, finance")
        self.industry_entry.grid(row=4, column=0, padx=15, pady=5, sticky="ew")
        
        # Category dropdown
        cat_label = ctk.CTkLabel(left_frame, text="Category", anchor="w")
        cat_label.grid(row=5, column=0, padx=15, pady=(10, 0), sticky="w")
        
        category_values = [CATEGORY_NAMES[k] for k in get_category_keys()]
        self.category_var = ctk.StringVar(value=category_values[0])
        self.category_dropdown = ctk.CTkComboBox(left_frame, values=category_values, variable=self.category_var, state="readonly")
        self.category_dropdown.grid(row=6, column=0, padx=15, pady=5, sticky="ew")
        
        # Country dropdown
        country_label = ctk.CTkLabel(left_frame, text="Country Filter", anchor="w")
        country_label.grid(row=7, column=0, padx=15, pady=(10, 0), sticky="w")
        
        country_values = [COUNTRY_NAMES[k] for k in get_country_keys()]
        self.country_var = ctk.StringVar(value=country_values[-1])  # Default: No Filter
        self.country_dropdown = ctk.CTkComboBox(left_frame, values=country_values, variable=self.country_var, state="readonly")
        self.country_dropdown.grid(row=8, column=0, padx=15, pady=5, sticky="ew")
        
        # Engine checkboxes
        engine_label = ctk.CTkLabel(left_frame, text="Search Engines", anchor="w")
        engine_label.grid(row=9, column=0, padx=15, pady=(15, 5), sticky="w")
        
        self.ddg_var = ctk.BooleanVar(value=True)
        self.ddg_checkbox = ctk.CTkCheckBox(left_frame, text="DuckDuckGo (Auto)", variable=self.ddg_var)
        self.ddg_checkbox.grid(row=10, column=0, padx=15, pady=2, sticky="w")
        
        self.bing_var = ctk.BooleanVar(value=True)
        self.bing_checkbox = ctk.CTkCheckBox(left_frame, text="Bing (Auto)", variable=self.bing_var)
        self.bing_checkbox.grid(row=11, column=0, padx=15, pady=2, sticky="w")
        
        self.google_var = ctk.BooleanVar(value=False)
        self.google_checkbox = ctk.CTkCheckBox(left_frame, text="Google (Manual Import)", variable=self.google_var)
        self.google_checkbox.grid(row=12, column=0, padx=15, pady=2, sticky="w")
        
        # Result limit
        limit_label = ctk.CTkLabel(left_frame, text="Results per Query", anchor="w")
        limit_label.grid(row=13, column=0, padx=15, pady=(15, 0), sticky="w")
        
        self.limit_slider = ctk.CTkSlider(left_frame, from_=10, to=40, number_of_steps=6)
        self.limit_slider.set(30)
        self.limit_slider.grid(row=14, column=0, padx=15, pady=5, sticky="ew")
        
        self.limit_value_label = ctk.CTkLabel(left_frame, text="30 results")
        self.limit_value_label.grid(row=15, column=0, padx=15, pady=0)
        self.limit_slider.configure(command=self._on_limit_change)
        
        # Buttons
        button_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        button_frame.grid(row=16, column=0, padx=15, pady=20, sticky="ew")
        button_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.start_button = ctk.CTkButton(button_frame, text="▶ Start Search", command=self._start_search, fg_color="#28a745", hover_color="#218838")
        self.start_button.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.stop_button = ctk.CTkButton(button_frame, text="⏹ Stop", command=self._stop_search, fg_color="#dc3545", hover_color="#c82333", state="disabled")
        self.stop_button.grid(row=0, column=1, padx=5, sticky="ew")
    
    def _create_center_panel(self):
        """Create the center results panel."""
        center_frame = ctk.CTkFrame(self, corner_radius=10)
        center_frame.grid(row=0, column=1, padx=5, pady=10, sticky="nsew")
        center_frame.grid_columnconfigure(0, weight=1)
        center_frame.grid_rowconfigure(1, weight=1)
        
        # Header
        header_frame = ctk.CTkFrame(center_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)
        
        results_label = ctk.CTkLabel(header_frame, text="Search Results", font=ctk.CTkFont(size=18, weight="bold"))
        results_label.grid(row=0, column=0, sticky="w")
        
        self.results_count_label = ctk.CTkLabel(header_frame, text="0 results", text_color="gray")
        self.results_count_label.grid(row=0, column=1, padx=10)
        
        # Results table using Treeview
        table_frame = ctk.CTkFrame(center_frame, fg_color="transparent")
        table_frame.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        table_frame.grid_columnconfigure(0, weight=1)
        table_frame.grid_rowconfigure(0, weight=1)
        
        # Create Treeview with scrollbars
        columns = ("URL", "Title", "Opportunity", "Country", "Signup", "Submit", "WriteForUs")
        
        self.tree = tk.ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        
        # Configure columns
        self.tree.heading("URL", text="URL", command=lambda: self._sort_column("URL"))
        self.tree.heading("Title", text="Title", command=lambda: self._sort_column("Title"))
        self.tree.heading("Opportunity", text="Opportunity", command=lambda: self._sort_column("Opportunity"))
        self.tree.heading("Country", text="Country", command=lambda: self._sort_column("Country"))
        self.tree.heading("Signup", text="Signup", command=lambda: self._sort_column("Signup"))
        self.tree.heading("Submit", text="Submit", command=lambda: self._sort_column("Submit"))
        self.tree.heading("WriteForUs", text="WriteForUs", command=lambda: self._sort_column("WriteForUs"))
        
        self.tree.column("URL", width=280, minwidth=150)
        self.tree.column("Title", width=130, minwidth=80)
        self.tree.column("Opportunity", width=180, minwidth=120)
        self.tree.column("Country", width=70, minwidth=50)
        self.tree.column("Signup", width=55, minwidth=40)
        self.tree.column("Submit", width=55, minwidth=40)
        self.tree.column("WriteForUs", width=65, minwidth=50)
        
        # Scrollbars
        y_scroll = ctk.CTkScrollbar(table_frame, command=self.tree.yview)
        x_scroll = ctk.CTkScrollbar(table_frame, orientation="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        
        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        
        # Style the Treeview
        style = tk.ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#2b2b2b", foreground="white", fieldbackground="#2b2b2b", rowheight=28)
        style.configure("Treeview.Heading", background="#1f538d", foreground="white", font=('Helvetica', 10, 'bold'))
        style.map("Treeview", background=[("selected", "#1f538d")])
    
    def _create_right_panel(self):
        """Create the right Google import panel."""
        right_frame = ctk.CTkFrame(self, corner_radius=10)
        right_frame.grid(row=0, column=2, padx=10, pady=10, sticky="nsew")
        right_frame.grid_columnconfigure(0, weight=1)
        right_frame.grid_rowconfigure(3, weight=1)
        
        # Title
        title_label = ctk.CTkLabel(right_frame, text="Google Manual Import", font=ctk.CTkFont(size=18, weight="bold"))
        title_label.grid(row=0, column=0, padx=15, pady=(15, 5))
        
        info_label = ctk.CTkLabel(right_frame, text="For safe Google searching:\n1. Click 'Open Google Search'\n2. Copy result URLs\n3. Paste below and click 'Process'", text_color="gray", justify="left", font=ctk.CTkFont(size=11))
        info_label.grid(row=1, column=0, padx=15, pady=5, sticky="w")
        
        # Open Google button
        self.google_button = ctk.CTkButton(right_frame, text="🔍 Open Google Search", command=self._open_google_search, fg_color="#4285f4", hover_color="#3367d6")
        self.google_button.grid(row=2, column=0, padx=15, pady=10, sticky="ew")
        
        # URL textbox
        url_label = ctk.CTkLabel(right_frame, text="Paste URLs (one per line):", anchor="w")
        url_label.grid(row=3, column=0, padx=15, pady=(10, 0), sticky="nw")
        
        self.url_textbox = ctk.CTkTextbox(right_frame, height=200)
        self.url_textbox.grid(row=4, column=0, padx=15, pady=5, sticky="nsew")
        
        # Import buttons
        import_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        import_frame.grid(row=5, column=0, padx=15, pady=10, sticky="ew")
        import_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.import_file_button = ctk.CTkButton(import_frame, text="📁 Import .txt", command=self._import_from_file, width=120)
        self.import_file_button.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.process_urls_button = ctk.CTkButton(import_frame, text="✓ Process URLs", command=self._process_manual_urls, width=120, fg_color="#28a745", hover_color="#218838")
        self.process_urls_button.grid(row=0, column=1, padx=5, sticky="ew")
        
        # URL count
        self.url_count_label = ctk.CTkLabel(right_frame, text="0 URLs pasted", text_color="gray")
        self.url_count_label.grid(row=6, column=0, padx=15, pady=5)
    
    def _create_bottom_panel(self):
        """Create the bottom status panel."""
        bottom_frame = ctk.CTkFrame(self, corner_radius=10, height=80)
        bottom_frame.grid(row=1, column=0, columnspan=3, padx=10, pady=(0, 10), sticky="ew")
        bottom_frame.grid_columnconfigure(1, weight=1)
        bottom_frame.grid_propagate(False)
        
        # Status label
        self.status_label = ctk.CTkLabel(bottom_frame, text="Ready to search", text_color="gray")
        self.status_label.grid(row=0, column=0, columnspan=3, padx=15, pady=(10, 5), sticky="w")
        
        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(bottom_frame, height=15)
        self.progress_bar.grid(row=1, column=0, columnspan=2, padx=15, pady=5, sticky="ew")
        self.progress_bar.set(0)
        
        # Export button
        self.export_button = ctk.CTkButton(bottom_frame, text="📥 Export to CSV", command=self._export_results, width=140)
        self.export_button.grid(row=1, column=2, padx=15, pady=5, sticky="e")
    
    def _bind_events(self):
        """Bind UI events."""
        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.url_textbox.bind("<KeyRelease>", self._update_url_count)
    
    def _on_limit_change(self, value):
        self.limit_value_label.configure(text=f"{int(value)} results")
    
    def _update_url_count(self, event=None):
        text = self.url_textbox.get("1.0", "end").strip()
        urls = parse_urls_from_text(text)
        self.url_count_label.configure(text=f"{len(urls)} URLs pasted")
    
    def _get_category_key(self) -> str:
        name = self.category_var.get()
        for k, v in CATEGORY_NAMES.items():
            if v == name:
                return k
        return "guest_blogs"
    
    def _get_country_key(self) -> str:
        name = self.country_var.get()
        for k, v in COUNTRY_NAMES.items():
            if v == name:
                return k
        return "none"
    
    def _sort_column(self, col):
        """Sort treeview by column."""
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        items.sort(reverse=hasattr(self, f"_sort_{col}_reverse") and getattr(self, f"_sort_{col}_reverse"))
        for index, (val, k) in enumerate(items):
            self.tree.move(k, "", index)
        setattr(self, f"_sort_{col}_reverse", not getattr(self, f"_sort_{col}_reverse", False))
    
    def _on_tree_double_click(self, event):
        """Open URL in browser on double-click."""
        selection = self.tree.selection()
        if selection:
            item = self.tree.item(selection[0])
            url = item["values"][0] if item["values"] else None
            if url:
                webbrowser.open(url)
    
    def _add_result_to_tree(self, result: Dict[str, Any]):
        """Add a result to the treeview."""
        url = result.get("url", "")[:65]
        title = result.get("title", "")[:35]
        opportunity = result.get("opportunity", "Unknown")[:25]
        country = result.get("country", "Unknown")
        signup = "✓" if result.get("has_signup") else ""
        submit = "✓" if result.get("has_submission") else ""
        write = "✓" if result.get("has_write_for_us") else ""
        
        self.tree.insert("", "end", values=(url, title, opportunity, country, signup, submit, write))
    
    def _clear_results(self):
        """Clear all results."""
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.results = []
        self.results_count_label.configure(text="0 results")
    
    def _update_results_count(self):
        self.results_count_label.configure(text=f"{len(self.results)} results")
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL for deduplication."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except:
            return ""
    
    def _set_status(self, text: str):
        self.status_label.configure(text=text)
    
    def _set_progress(self, value: float):
        self.progress_bar.set(max(0, min(1, value)))
    
    def _set_searching(self, searching: bool):
        self.is_searching = searching
        if searching:
            self.start_button.configure(state="disabled")
            self.stop_button.configure(state="normal")
        else:
            self.start_button.configure(state="normal")
            self.stop_button.configure(state="disabled")
    
    def _process_messages(self):
        """Process messages from worker threads."""
        try:
            while True:
                msg = self.message_queue.get_nowait()
                msg_type = msg.get("type")
                
                if msg_type == "status":
                    self._set_status(msg.get("text", ""))
                elif msg_type == "progress":
                    self._set_progress(msg.get("value", 0))
                elif msg_type == "result":
                    result = msg.get("data", {})
                    self.results.append(result)
                    self._add_result_to_tree(result)
                    self._update_results_count()
                elif msg_type == "done":
                    self._set_searching(False)
                    self._set_status(msg.get("text", "Search complete"))
                elif msg_type == "error":
                    messagebox.showerror("Error", msg.get("text", "Unknown error"))
                    self._set_searching(False)
        except queue.Empty:
            pass
        
        self.after(100, self._process_messages)
    
    def _start_search(self):
        """Start the search process."""
        keyword = self.keyword_entry.get().strip()
        if not keyword:
            messagebox.showwarning("Warning", "Please enter a primary keyword")
            return
        
        if not self.ddg_var.get() and not self.bing_var.get():
            if self.google_var.get():
                messagebox.showinfo("Info", "For Google Manual Import:\n\n1. Click 'Open Google Search' button\n2. Copy URLs from the results\n3. Paste into the textbox\n4. Click 'Process URLs'\n\nThe Start Search button is for DuckDuckGo/Bing only.")
            else:
                messagebox.showwarning("Warning", "Please select at least one search engine")
            return
        
        self._clear_results()
        self._set_searching(True)
        self.stop_requested = False
        self.search_engine.reset_blocked_engines()
        
        # Start search in background thread
        thread = threading.Thread(target=self._search_worker, daemon=True)
        thread.start()
    
    def _stop_search(self):
        """Request to stop the search."""
        self.stop_requested = True
        self._set_status("Stopping...")
    
    def _search_worker(self):
        """Background worker for searching."""
        try:
            keyword = self.keyword_entry.get().strip()
            industry = self.industry_entry.get().strip()
            category = self._get_category_key()
            country = self._get_country_key()
            max_results = int(self.limit_slider.get())
            
            engines = []
            if self.ddg_var.get():
                engines.append("duckduckgo")
            if self.bing_var.get():
                engines.append("bing")
            
            # Generate queries
            queries = generate_queries(keyword, industry, category, country, MAX_QUERIES)
            
            if not queries:
                self.message_queue.put({"type": "error", "text": "No queries generated"})
                return
            
            all_results = []
            seen_domains = set()  # Track domains to prevent duplicates
            total_steps = len(queries) * len(engines)
            current_step = 0
            
            self.message_queue.put({"type": "status", "text": "Searching (collecting results)..."})
            
            for query_info in queries:
                if self.stop_requested:
                    break
                
                query = query_info["query"]
                
                for engine in engines:
                    if self.stop_requested:
                        break
                    
                    current_step += 1
                    progress = current_step / total_steps
                    
                    self.message_queue.put({"type": "status", "text": f"[{engine.title()}] {query[:40]}..."})
                    self.message_queue.put({"type": "progress", "value": progress * 0.5})
                    
                    # Check cache first
                    cached = get_cached_results(query, engine)
                    if cached:
                        for r in cached:
                            # Skip if we already have this domain
                            domain = self._extract_domain(r.get("url", ""))
                            if domain and domain not in seen_domains:
                                seen_domains.add(domain)
                                r["category"] = CATEGORY_NAMES.get(category, category)
                                r["country"] = COUNTRY_NAMES.get(country, country)
                                all_results.append(r)
                        continue
                    
                    # Search
                    results, blocked, error = self.search_engine.search(query, engine, max_results)
                    
                    if blocked:
                        self.message_queue.put({"type": "status", "text": f"[{engine.title()}] Rate limited - trying next..."})
                        continue
                    
                    # Add metadata, skip duplicates
                    for r in results:
                        domain = self._extract_domain(r.get("url", ""))
                        if domain and domain not in seen_domains:
                            seen_domains.add(domain)
                            r["category"] = CATEGORY_NAMES.get(category, category)
                            r["country"] = COUNTRY_NAMES.get(country, country)
                            all_results.append(r)
                    
                    cache_results(query, engine, results)
                    
                    # Check total limit
                    if len(all_results) >= MAX_TOTAL_URLS:
                        break
                
                if len(all_results) >= MAX_TOTAL_URLS:
                    break
            
            # Apply final limits
            all_results = apply_url_limits(all_results, MAX_TOTAL_URLS, MAX_PER_DOMAIN)
            
            self.message_queue.put({"type": "status", "text": f"Found {len(all_results)} unique sites. Analyzing..."})
            
            # Verify URLs
            if all_results and not self.stop_requested:
                urls = [r["url"] for r in all_results]
                
                def verify_progress(current, total, url):
                    progress = 0.5 + (current / total) * 0.5
                    self.message_queue.put({"type": "progress", "value": progress})
                    self.message_queue.put({"type": "status", "text": f"Analyzing {current}/{total}..."})
                
                verifications = verify_urls_batch(urls, verify_progress)
                all_results = merge_verification_results(all_results, verifications)
            
            # Now display all unique results
            self._clear_results_safe()
            for r in all_results:
                self.results.append(r)
                self.message_queue.put({"type": "result", "data": r})
            
            self.results = all_results
            self.message_queue.put({"type": "progress", "value": 1.0})
            self.message_queue.put({"type": "done", "text": f"Complete! Found {len(all_results)} results"})
            
        except Exception as e:
            logger.exception("Search error")
            self.message_queue.put({"type": "error", "text": str(e)})
            self.message_queue.put({"type": "done", "text": "Search failed"})
    
    def _clear_results_safe(self):
        """Thread-safe result clearing via after()."""
        self.after(0, self._clear_results)
    
    def _open_google_search(self):
        """Open Google search in browser."""
        keyword = self.keyword_entry.get().strip()
        if not keyword:
            messagebox.showwarning("Warning", "Please enter a keyword first")
            return
        
        industry = self.industry_entry.get().strip()
        category = self._get_category_key()
        country = self._get_country_key()
        
        queries = generate_queries(keyword, industry, category, country, 1)
        if queries:
            url = get_google_search_url(queries[0]["query"])
            webbrowser.open(url)
            self._set_status(f"Opened Google search for: {queries[0]['query'][:50]}...")
    
    def _import_from_file(self):
        """Import URLs from a text file."""
        filepath = filedialog.askopenfilename(
            title="Select URL file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filepath:
            urls = import_urls_from_file(filepath)
            if urls:
                current = self.url_textbox.get("1.0", "end").strip()
                if current:
                    current += "\n"
                self.url_textbox.delete("1.0", "end")
                self.url_textbox.insert("1.0", current + "\n".join(urls))
                self._update_url_count()
                self._set_status(f"Imported {len(urls)} URLs from file")
    
    def _process_manual_urls(self):
        """Process manually entered URLs with analysis."""
        text = self.url_textbox.get("1.0", "end").strip()
        urls = parse_urls_from_text(text)
        
        if not urls:
            messagebox.showwarning("Warning", "No valid URLs found")
            return
        
        # Deduplicate URLs
        unique_urls = list(dict.fromkeys(urls))  # Preserve order
        
        self._set_status(f"Analyzing {len(unique_urls)} URLs (detecting type & country)...")
        self._set_progress(0.1)
        
        # Verify in background - verifier now detects type and country
        def verify_worker():
            try:
                def progress_cb(current, total, url):
                    self.message_queue.put({"type": "progress", "value": current / total})
                    self.message_queue.put({"type": "status", "text": f"Analyzing {current}/{total}: {url[:50]}..."})
                
                # Verify URLs - this now includes type detection and country detection
                verifications = verify_urls_batch(unique_urls, progress_cb)
                
                # Use verification results directly (they have all the info we need)
                for v in verifications:
                    self.results.append(v)
                    self.message_queue.put({"type": "result", "data": v})
                
                self.message_queue.put({"type": "done", "text": f"Analyzed {len(verifications)} URLs - check Type & Country columns!"})
            except Exception as e:
                self.message_queue.put({"type": "error", "text": str(e)})
        
        thread = threading.Thread(target=verify_worker, daemon=True)
        thread.start()
        
        # Clear textbox
        self.url_textbox.delete("1.0", "end")
        self._update_url_count()
    
    def _export_results(self):
        """Export results to CSV."""
        if not self.results:
            messagebox.showwarning("Warning", "No results to export")
            return
        
        filepath = filedialog.asksaveasfilename(
            title="Save CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if filepath:
            try:
                export_to_csv(self.results, filename=os.path.basename(filepath), directory=os.path.dirname(filepath))
                self._set_status(f"Exported {len(self.results)} results to {filepath}")
                messagebox.showinfo("Success", f"Exported {len(self.results)} results")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {e}")


def main():
    """Main entry point."""
    app = BacklinkFinderApp()
    app.mainloop()


if __name__ == "__main__":
    main()
