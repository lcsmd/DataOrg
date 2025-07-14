#!/usr/bin/env python3
"""
File Deduplicator for Unified Data Organization and Automation Framework

This script identifies and handles duplicate files across the framework by:
- Calculating and comparing file hashes
- Identifying exact duplicates
- Handling duplicates according to configured strategy (symlink, hardlink, delete, etc.)
- Generating detailed reports of duplication findings
"""

import os
import sys
import time
import json
import logging
import hashlib
import argparse
import datetime
import shutil
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional, Any, DefaultDict
from collections import defaultdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"deduplicator_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("FileDeduplicator")

# Constants
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(PROJECT_ROOT, "config", "deduplicator_config.json")
REPORT_DIR = os.path.join(PROJECT_ROOT, "reports")


class FileDeduplicator:
    """Main class for identifying and handling duplicate files."""
    
    def __init__(self, config_file: str = CONFIG_FILE, dry_run: bool = False):
        """Initialize the file deduplicator.
        
        Args:
            config_file: Path to configuration file
            dry_run: If True, no actual file operations will be performed
        """
        self.config_file = config_file
        self.dry_run = dry_run
        self.config = self._load_config()
        
        # Create reports directory if it doesn't exist
        os.makedirs(REPORT_DIR, exist_ok=True)
        
        # Dictionary to store file hashes
        # hash -> [file_paths]
        self.hash_map = defaultdict(list)
        
        # Statistics
        self.stats = {
            "total_files": 0,
            "unique_files": 0,
            "duplicate_files": 0,
            "space_saved": 0,  # in bytes
            "duplicate_groups": 0
        }
        
        logger.info(f"FileDeduplicator initialized. Dry run: {dry_run}")

    def _load_config(self) -> Dict:
        """Load configuration from a JSON file.
        
        If the file doesn't exist, create a default configuration.
        """
        if not os.path.exists(self.config_file):
            logger.warning(f"Config file {self.config_file} not found. Creating default configuration.")
            # Create the config directory if it doesn't exist
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            
            default_config = {
                "scan_paths": [
                    os.path.join(PROJECT_ROOT, "personal"),
                    os.path.join(PROJECT_ROOT, "professional"),
                    os.path.join(PROJECT_ROOT, "academic"),
                    os.path.join(PROJECT_ROOT, "legal"),
                    os.path.join(PROJECT_ROOT, "clinical"),
                    os.path.join(PROJECT_ROOT, "technical")
                ],
                "action": "report",  # Options: report, symlink, hardlink, delete
                "hash_algorithm": "sha256",  # Options: md5, sha1, sha256
                "min_file_size": 1024,  # bytes
                "max_file_size": 1024 * 1024 * 1024,  # 1 GB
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
                "chunk_size": 8192,  # bytes, for reading files in chunks
                "preservation_rules": {
                    "prefer_categories": ["professional", "academic", "legal"],
                    "prefer_newer": True,
                    "prefer_higher_resolution": True  # For images
                }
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

    def calculate_file_hash(self, file_path: str) -> str:
        """Calculate the hash of a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            The file hash as a hexadecimal string
        """
        hash_algorithm = self.config["hash_algorithm"]
        
        if hash_algorithm == "md5":
            hash_func = hashlib.md5()
        elif hash_algorithm == "sha1":
            hash_func = hashlib.sha1()
        else:  # default to sha256
            hash_func = hashlib.sha256()
        
        chunk_size = self.config["chunk_size"]
        
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(chunk_size), b""):
                    hash_func.update(chunk)
            
            return hash_func.hexdigest()
        except Exception as e:
            logger.error(f"Error calculating hash for {file_path}: {e}")
            return None

    def scan_directories(self) -> None:
        """Scan the configured directories and build the hash map."""
        logger.info("Starting directory scan")
        
        for path in self.config["scan_paths"]:
            if not os.path.exists(path):
                logger.warning(f"Path does not exist: {path}")
                continue
            
            logger.info(f"Scanning directory: {path}")
            
            for root, dirs, files in os.walk(path):
                # Skip excluded directories
                dirs[:] = [d for d in dirs if d not in self.config["excluded_dirs"]]
                
                for file in files:
                    if file in self.config["excluded_files"]:
                        continue
                    
                    file_path = os.path.join(root, file)
                    try:
                        file_size = os.path.getsize(file_path)
                        
                        # Skip files outside the configured size range
                        if file_size < self.config["min_file_size"] or file_size > self.config["max_file_size"]:
                            continue
                        
                        self.stats["total_files"] += 1
                        
                        # Calculate hash and add to hash map
                        file_hash = self.calculate_file_hash(file_path)
                        if file_hash:
                            self.hash_map[file_hash].append({
                                "path": file_path,
                                "size": file_size,
                                "mtime": os.path.getmtime(file_path)
                            })
                        
                        # Log progress periodically
                        if self.stats["total_files"] % 100 == 0:
                            logger.info(f"Processed {self.stats['total_files']} files")
                    
                    except Exception as e:
                        logger.error(f"Error processing file {file_path}: {e}")
        
        # Calculate statistics
        self.stats["unique_files"] = len(self.hash_map)
        
        # Count duplicate files and groups
        for file_hash, files in self.hash_map.items():
            if len(files) > 1:
                self.stats["duplicate_groups"] += 1
                self.stats["duplicate_files"] += len(files) - 1
                
                # Calculate space that could be saved
                file_size = files[0]["size"]
                self.stats["space_saved"] += file_size * (len(files) - 1)
        
        logger.info(f"Directory scan complete. {self.stats['total_files']} files processed, "
                   f"{self.stats['duplicate_groups']} duplicate groups found, "
                   f"{self.stats['duplicate_files']} duplicate files.")

    def determine_primary_file(self, files: List[Dict]) -> Dict:
        """Determine the primary file to keep from a group of duplicates.
        
        Args:
            files: List of file information dictionaries
            
        Returns:
            The file information dictionary for the primary file
        """
        # Sort by category preference if configured
        preferred_categories = self.config["preservation_rules"].get("prefer_categories", [])
        if preferred_categories:
            for category in preferred_categories:
                for file in files:
                    file_path = file["path"]
                    if category in file_path:
                        return file
        
        # Prefer newer files if configured
        if self.config["preservation_rules"].get("prefer_newer", True):
            return max(files, key=lambda x: x["mtime"])
        
        # Default: return the first file
        return files[0]

    def handle_duplicates(self) -> None:
        """Handle duplicate files according to the configured action."""
        action = self.config["action"]
        logger.info(f"Handling duplicates with action: {action}")
        
        # Dictionary to store report data
        report_data = {
            "timestamp": datetime.datetime.now().isoformat(),
            "statistics": self.stats,
            "duplicate_groups": []
        }
        
        for file_hash, files in self.hash_map.items():
            if len(files) <= 1:
                continue
            
            # Determine the primary file to keep
            primary_file = self.determine_primary_file(files)
            
            # Create report entry for this group
            group_entry = {
                "hash": file_hash,
                "primary_file": primary_file["path"],
                "duplicates": [f["path"] for f in files if f["path"] != primary_file["path"]],
                "size": primary_file["size"]
            }
            report_data["duplicate_groups"].append(group_entry)
            
            if action == "report":
                # Just report, no action
                continue
            
            elif not self.dry_run:
                for file in files:
                    if file["path"] == primary_file["path"]:
                        continue
                    
                    if action == "symlink":
                        try:
                            os.remove(file["path"])
                            os.symlink(primary_file["path"], file["path"])
                            logger.info(f"Created symlink: {file['path']} -> {primary_file['path']}")
                        except Exception as e:
                            logger.error(f"Failed to create symlink {file['path']}: {e}")
                    
                    elif action == "hardlink":
                        try:
                            os.remove(file["path"])
                            os.link(primary_file["path"], file["path"])
                            logger.info(f"Created hardlink: {file['path']} -> {primary_file['path']}")
                        except Exception as e:
                            logger.error(f"Failed to create hardlink {file['path']}: {e}")
                    
                    elif action == "delete":
                        try:
                            os.remove(file["path"])
                            logger.info(f"Deleted duplicate file: {file['path']}")
                        except Exception as e:
                            logger.error(f"Failed to delete file {file['path']}: {e}")
            else:
                logger.info(f"[DRY RUN] Would perform action '{action}' on: {[f['path'] for f in files[1:]]}")
        
        # Generate report
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(REPORT_DIR, f"duplicates_{timestamp}.json")
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        logger.info(f"Report generated: {report_file}")

    def run(self) -> None:
        """Run the deduplication process."""
        logger.info("Starting deduplication process")
        
        start_time = time.time()
        self.scan_directories()
        self.handle_duplicates()
        end_time = time.time()
        
        duration = end_time - start_time
        logger.info(f"Deduplication completed in {duration:.2f} seconds")
        
        self.print_summary()

    def print_summary(self) -> None:
        """Print a summary of the deduplication results."""
        print("\n" + "=" * 50)
        print("FILE DEDUPLICATION SUMMARY")
        print("=" * 50)
        print(f"Total files scanned: {self.stats['total_files']}")
        print(f"Unique files: {self.stats['unique_files']}")
        print(f"Duplicate groups: {self.stats['duplicate_groups']}")
        print(f"Duplicate files: {self.stats['duplicate_files']}")
        print(f"Potential space savings: {self.stats['space_saved'] / (1024 * 1024):.2f} MB")
        print(f"Action performed: {self.config['action']}" + (" (DRY RUN)" if self.dry_run else ""))
        print("=" * 50)
        
        # Suggest next steps
        if self.stats['duplicate_groups'] > 0:
            print("\nNext Steps:")
            report_files = [f for f in os.listdir(REPORT_DIR) if f.startswith("duplicates_")]
            latest_report = sorted(report_files)[-1] if report_files else None
            
            if latest_report:
                print(f"- Review the detailed report: {os.path.join(REPORT_DIR, latest_report)}")
            
            if self.dry_run:
                print("- Run again without --dry-run to perform the actual deduplication")
            
            if self.config["action"] == "report":
                print("- Update the config to use 'symlink', 'hardlink', or 'delete' action")
            
            print("- Consider adjusting the configuration to fine-tune the deduplication process")
        print()


def main():
    parser = argparse.ArgumentParser(description="File Deduplicator for Unified Data Organization")
    parser.add_argument("--dry-run", action="store_true", help="Simulate deduplication without making changes")
    parser.add_argument("--config", type=str, default=CONFIG_FILE, help="Path to configuration file")
    parser.add_argument("--action", choices=["report", "symlink", "hardlink", "delete"], 
                        help="Override the action to take for duplicates")
    
    args = parser.parse_args()
    
    deduplicator = FileDeduplicator(config_file=args.config, dry_run=args.dry_run)
    
    # Override action if specified
    if args.action:
        deduplicator.config["action"] = args.action
    
    deduplicator.run()


if __name__ == "__main__":
    main()
