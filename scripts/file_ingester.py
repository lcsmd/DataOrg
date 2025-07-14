#!/usr/bin/env python3
"""
File Ingester for Unified Data Organization and Automation Framework

This script handles the ingestion of files from various sources, including:
- Local directories
- Email attachments
- Cloud storage (iCloud)
- Network attached storage (NAS)
- Virtual machines

It processes the files according to their type and moves them to the appropriate
directory in the unified framework.
"""

import os
import sys
import shutil
import logging
import datetime
import hashlib
import json
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"ingester_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("FileIngester")

# Constants
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(PROJECT_ROOT, "config", "ingester_config.json")
DATA_CATEGORIES = ["personal", "professional", "academic", "legal", "clinical", "technical"]


class FileIngester:
    """Main class for handling file ingestion from various sources."""

    def __init__(self, config_file: str = CONFIG_FILE, dry_run: bool = False):
        """Initialize the file ingester.
        
        Args:
            config_file: Path to the configuration file
            dry_run: If True, no actual file operations will be performed
        """
        self.dry_run = dry_run
        self.config = self._load_config(config_file)
        self.stats = {
            "processed": 0,
            "skipped": 0,
            "errors": 0,
            "by_category": {cat: 0 for cat in DATA_CATEGORIES}
        }
        logger.info(f"FileIngester initialized. Dry run: {dry_run}")

    def _load_config(self, config_file: str) -> Dict:
        """Load configuration from a JSON file.
        
        If the file doesn't exist, create a default configuration.
        """
        if not os.path.exists(config_file):
            logger.warning(f"Config file {config_file} not found. Creating default configuration.")
            # Create the config directory if it doesn't exist
            os.makedirs(os.path.dirname(config_file), exist_ok=True)
            
            default_config = {
                "sources": {
                    "local": [
                        {"path": "~/Documents", "category": "personal"},
                        {"path": "~/Downloads", "category": "personal"}
                    ],
                    "email": [],  # Will be implemented in future versions
                    "cloud": [],  # Will be implemented in future versions
                    "nas": [],    # Will be implemented in future versions
                    "vm": []      # Will be implemented in future versions
                },
                "file_types": {
                    "documents": [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt"],
                    "images": [".jpg", ".jpeg", ".png", ".gif", ".tiff", ".bmp", ".svg"],
                    "audio": [".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a"],
                    "video": [".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm"],
                    "code": [".py", ".js", ".java", ".c", ".cpp", ".h", ".html", ".css", ".php", ".rb"]
                },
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
            
            with open(config_file, 'w') as f:
                json.dump(default_config, f, indent=4)
            
            return default_config
        
        try:
            with open(config_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config file: {e}")
            sys.exit(1)

    def ingest_local_files(self) -> None:
        """Ingest files from local directories."""
        local_sources = self.config["sources"]["local"]
        
        for source in local_sources:
            path = os.path.expanduser(source["path"])
            category = source["category"]
            
            if not os.path.exists(path):
                logger.warning(f"Local source path does not exist: {path}")
                continue
            
            logger.info(f"Processing local source: {path} (category: {category})")
            
            # Walk through the directory
            for root, dirs, files in os.walk(path):
                # Skip excluded directories
                dirs[:] = [d for d in dirs if d not in self.config["excluded_dirs"]]
                
                for file in files:
                    # Skip excluded files
                    if file in self.config["excluded_files"]:
                        continue
                    
                    try:
                        file_path = os.path.join(root, file)
                        self._process_file(file_path, category)
                    except Exception as e:
                        logger.error(f"Error processing file {file_path}: {e}")
                        self.stats["errors"] += 1

    def _process_file(self, file_path: str, category: str) -> None:
        """Process a single file.
        
        Args:
            file_path: Path to the file
            category: Target category for the file
        """
        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            logger.warning(f"File does not exist or is not a file: {file_path}")
            self.stats["skipped"] += 1
            return
        
        # Check file size
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        if file_size_mb > self.config["max_file_size_mb"]:
            logger.warning(f"File exceeds maximum size ({file_size_mb:.2f} MB): {file_path}")
            self.stats["skipped"] += 1
            return
        
        # Get file type
        _, ext = os.path.splitext(file_path)
        ext = ext.lower()
        
        # Determine file type category
        file_type = "other"
        for type_cat, extensions in self.config["file_types"].items():
            if ext in extensions:
                file_type = type_cat
                break
        
        # Calculate file hash (MD5)
        file_hash = self._calculate_hash(file_path)
        
        # Create destination path
        dest_dir = os.path.join(PROJECT_ROOT, category, file_type)
        os.makedirs(dest_dir, exist_ok=True)
        
        # Use hash as part of filename to avoid collisions
        filename = os.path.basename(file_path)
        name, ext = os.path.splitext(filename)
        dest_path = os.path.join(dest_dir, f"{name}_{file_hash[:8]}{ext}")
        
        logger.info(f"Processing file: {file_path} -> {dest_path}")
        
        if not self.dry_run:
            try:
                shutil.copy2(file_path, dest_path)
                logger.info(f"File copied successfully: {dest_path}")
                self.stats["processed"] += 1
                self.stats["by_category"][category] += 1
            except Exception as e:
                logger.error(f"Failed to copy file {file_path}: {e}")
                self.stats["errors"] += 1
        else:
            logger.info(f"[DRY RUN] Would copy file: {file_path} -> {dest_path}")
            self.stats["processed"] += 1
            self.stats["by_category"][category] += 1

    def _calculate_hash(self, file_path: str) -> str:
        """Calculate MD5 hash of a file."""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def ingest_all(self) -> None:
        """Ingest files from all configured sources."""
        logger.info("Starting ingestion from all sources")
        
        # Process local files
        self.ingest_local_files()
        
        # The following sources will be implemented in future versions
        # self.ingest_email_attachments()
        # self.ingest_cloud_files()
        # self.ingest_nas_files()
        # self.ingest_vm_files()
        
        logger.info(f"Ingestion complete. Stats: {json.dumps(self.stats, indent=2)}")

    def print_report(self) -> None:
        """Print a summary report of the ingestion."""
        print("\n" + "=" * 50)
        print("FILE INGESTION REPORT")
        print("=" * 50)
        print(f"Files processed: {self.stats['processed']}")
        print(f"Files skipped: {self.stats['skipped']}")
        print(f"Errors encountered: {self.stats['errors']}")
        print("\nBy Category:")
        for cat, count in self.stats["by_category"].items():
            if count > 0:
                print(f"  - {cat.capitalize()}: {count}")
        print("=" * 50)


def main():
    parser = argparse.ArgumentParser(description="File Ingester for Unified Data Organization")
    parser.add_argument("--dry-run", action="store_true", help="Simulate file operations without making changes")
    parser.add_argument("--config", type=str, default=CONFIG_FILE, help="Path to configuration file")
    
    args = parser.parse_args()
    
    ingester = FileIngester(config_file=args.config, dry_run=args.dry_run)
    ingester.ingest_all()
    ingester.print_report()


if __name__ == "__main__":
    main()
