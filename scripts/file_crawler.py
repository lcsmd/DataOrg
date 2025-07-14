#!/usr/bin/env python3
"""
File Crawler for Unified Data Organization and Automation Framework

This script continuously monitors directories for new, modified, or deleted files
and triggers ingestion processes when changes are detected. It features:

- Recursive directory monitoring
- File change detection (new, modified, deleted)
- JSON-based state persistence
- Integration with the file_ingester.py script
- Configurable polling intervals and exclusion patterns
"""

import os
import sys
import time
import json
import logging
import hashlib
import argparse
import datetime
import subprocess
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"crawler_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("FileCrawler")

# Constants
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(PROJECT_ROOT, "config", "crawler_config.json")
STATE_FILE = os.path.join(PROJECT_ROOT, "state", "crawler_state.json")
INGESTER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "file_ingester.py")


class FileCrawler:
    """Main class for crawling directories and detecting file changes."""
    
    def __init__(self, config_file: str = CONFIG_FILE, state_file: str = STATE_FILE):
        """Initialize the file crawler.
        
        Args:
            config_file: Path to configuration file
            state_file: Path to state persistence file
        """
        self.config_file = config_file
        self.state_file = state_file
        self.config = self._load_config()
        self.state = self._load_state()
        self.current_files = {}  # Will store current file states during scan
        
        # Ensure state directory exists
        os.makedirs(os.path.dirname(state_file), exist_ok=True)
        
        logger.info("FileCrawler initialized")

    def _load_config(self) -> Dict:
        """Load configuration from a JSON file.
        
        If the file doesn't exist, create a default configuration.
        """
        if not os.path.exists(self.config_file):
            logger.warning(f"Config file {self.config_file} not found. Creating default configuration.")
            # Create the config directory if it doesn't exist
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            
            default_config = {
                "watch_directories": [
                    {"path": "~/Documents", "category": "personal", "recursive": True},
                    {"path": "~/Downloads", "category": "personal", "recursive": True}
                ],
                "polling_interval_seconds": 300,  # 5 minutes
                "excluded_dirs": [
                    "node_modules",
                    "__pycache__",
                    ".git",
                    "venv",
                    ".venv"
                ],
                "excluded_files": [
                    ".DS_Store",
                    "Thumbs.db",
                    ".gitignore"
                ],
                "max_file_size_mb": 500
            }
            
            with open(self.config_file, 'w') as f:
                json.dump(default_config, f, indent=4)
            
            return default_config
        
        try:
            with open(self.config_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config file: {e}")
            sys.exit(1)

    def _load_state(self) -> Dict:
        """Load state from the state file.
        
        If the file doesn't exist, return an empty state.
        """
        if not os.path.exists(self.state_file):
            logger.info("State file not found. Starting with empty state.")
            return {"last_run": None, "files": {}}
        
        try:
            with open(self.state_file, 'r') as f:
                state = json.load(f)
                logger.info(f"Loaded state with {len(state.get('files', {}))} files from previous run")
                return state
        except Exception as e:
            logger.error(f"Failed to load state file: {e}")
            return {"last_run": None, "files": {}}

    def _save_state(self) -> None:
        """Save the current state to the state file."""
        try:
            # Update the state with current files and timestamp
            self.state["files"] = self.current_files
            self.state["last_run"] = datetime.datetime.now().isoformat()
            
            with open(self.state_file, 'w') as f:
                json.dump(self.state, f, indent=4)
            
            logger.info(f"State saved with {len(self.current_files)} files")
        except Exception as e:
            logger.error(f"Failed to save state: {e}")

    def calculate_file_signature(self, file_path: str) -> Dict:
        """Calculate a signature for a file.
        
        The signature includes file size, modification time, and a partial hash.
        
        Args:
            file_path: Path to the file
            
        Returns:
            A dictionary containing file signature information
        """
        try:
            stats = os.stat(file_path)
            size = stats.st_size
            mtime = stats.st_mtime
            
            # Calculate partial hash (first 4KB) for quick comparison
            hash_md5 = hashlib.md5()
            with open(file_path, "rb") as f:
                hash_md5.update(f.read(4096))
            partial_hash = hash_md5.hexdigest()
            
            return {
                "size": size,
                "mtime": mtime,
                "partial_hash": partial_hash,
                "last_seen": datetime.datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"Error calculating file signature for {file_path}: {e}")
            return None

    def scan_directory(self, directory: Dict) -> None:
        """Scan a directory and update the current files state.
        
        Args:
            directory: Dictionary containing directory information
        """
        path = os.path.expanduser(directory["path"])
        category = directory["category"]
        recursive = directory.get("recursive", True)
        
        if not os.path.exists(path):
            logger.warning(f"Directory does not exist: {path}")
            return
        
        logger.info(f"Scanning directory: {path} (category: {category}, recursive: {recursive})")
        
        if recursive:
            for root, dirs, files in os.walk(path):
                # Skip excluded directories
                dirs[:] = [d for d in dirs if d not in self.config["excluded_dirs"]]
                
                # Process files in this directory
                for file in files:
                    if file in self.config["excluded_files"]:
                        continue
                    
                    file_path = os.path.join(root, file)
                    if os.path.isfile(file_path):
                        self._process_file_entry(file_path, category)
        else:
            # Non-recursive scan
            for entry in os.scandir(path):
                if entry.is_file() and entry.name not in self.config["excluded_files"]:
                    self._process_file_entry(entry.path, category)

    def _process_file_entry(self, file_path: str, category: str) -> None:
        """Process a single file entry during scanning.
        
        Args:
            file_path: Path to the file
            category: Category assigned to the directory containing this file
        """
        try:
            # Check file size
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            if file_size_mb > self.config["max_file_size_mb"]:
                logger.debug(f"Skipping large file ({file_size_mb:.2f} MB): {file_path}")
                return
            
            # Calculate file signature
            signature = self.calculate_file_signature(file_path)
            if signature:
                self.current_files[file_path] = {
                    "signature": signature,
                    "category": category
                }
        except Exception as e:
            logger.error(f"Error processing file entry {file_path}: {e}")

    def compare_states(self) -> Tuple[List[str], List[str], List[str]]:
        """Compare current state with previous state to identify changes.
        
        Returns:
            Tuple of (new_files, modified_files, deleted_files)
        """
        new_files = []
        modified_files = []
        deleted_files = []
        
        previous_files = self.state.get("files", {})
        
        # Find new and modified files
        for file_path, info in self.current_files.items():
            if file_path not in previous_files:
                new_files.append((file_path, info["category"]))
            else:
                prev_sig = previous_files[file_path]["signature"]
                curr_sig = info["signature"]
                
                # Check if file has been modified
                if (prev_sig["size"] != curr_sig["size"] or
                    prev_sig["mtime"] != curr_sig["mtime"] or
                    prev_sig["partial_hash"] != curr_sig["partial_hash"]):
                    modified_files.append((file_path, info["category"]))
        
        # Find deleted files
        for file_path in previous_files:
            if file_path not in self.current_files:
                deleted_files.append(file_path)
        
        return new_files, modified_files, deleted_files

    def trigger_ingestion(self, files: List[Tuple[str, str]], action: str) -> None:
        """Trigger the file ingester for the specified files.
        
        Args:
            files: List of (file_path, category) tuples
            action: Description of the action (e.g., "new", "modified")
        """
        if not files:
            return
        
        logger.info(f"Triggering ingestion for {len(files)} {action} files")
        
        # Group files by category
        files_by_category = {}
        for file_path, category in files:
            if category not in files_by_category:
                files_by_category[category] = []
            files_by_category[category].append(file_path)
        
        # Trigger ingestion for each category
        for category, file_paths in files_by_category.items():
            # Create a temporary file list
            temp_list_file = os.path.join(
                PROJECT_ROOT, 
                "state", 
                f"ingest_list_{category}_{int(time.time())}.txt"
            )
            
            with open(temp_list_file, 'w') as f:
                for file_path in file_paths:
                    f.write(f"{file_path}\n")
            
            # Call the ingester script
            try:
                cmd = [
                    sys.executable,
                    INGESTER_SCRIPT,
                    "--category", category,
                    "--file-list", temp_list_file
                ]
                
                logger.info(f"Running command: {' '.join(cmd)}")
                # Start the process but don't wait for it to complete
                subprocess.Popen(cmd)
                
            except Exception as e:
                logger.error(f"Failed to trigger ingestion: {e}")

    def run_once(self) -> None:
        """Run a single crawl cycle."""
        logger.info("Starting crawl cycle")
        
        # Reset current files for this scan
        self.current_files = {}
        
        # Scan all watch directories
        for directory in self.config["watch_directories"]:
            self.scan_directory(directory)
        
        # Compare with previous state
        new_files, modified_files, deleted_files = self.compare_states()
        
        logger.info(f"Changes detected: {len(new_files)} new, {len(modified_files)} modified, {len(deleted_files)} deleted")
        
        # Trigger ingestion for new and modified files
        self.trigger_ingestion(new_files, "new")
        self.trigger_ingestion(modified_files, "modified")
        
        # Save the new state
        self._save_state()
        
        logger.info("Crawl cycle completed")

    def run_continuous(self) -> None:
        """Run the crawler in continuous mode, with polling."""
        logger.info("Starting continuous crawler")
        
        try:
            while True:
                self.run_once()
                
                interval = self.config["polling_interval_seconds"]
                logger.info(f"Sleeping for {interval} seconds")
                time.sleep(interval)
                
        except KeyboardInterrupt:
            logger.info("Crawler stopped by user")
        except Exception as e:
            logger.error(f"Error in crawler: {e}")
            raise


def main():
    parser = argparse.ArgumentParser(description="File Crawler for Unified Data Organization")
    parser.add_argument("--once", action="store_true", help="Run a single scan cycle instead of continuous mode")
    parser.add_argument("--config", type=str, default=CONFIG_FILE, help="Path to configuration file")
    parser.add_argument("--state", type=str, default=STATE_FILE, help="Path to state file")
    
    args = parser.parse_args()
    
    crawler = FileCrawler(config_file=args.config, state_file=args.state)
    
    if args.once:
        crawler.run_once()
    else:
        crawler.run_continuous()


if __name__ == "__main__":
    main()
