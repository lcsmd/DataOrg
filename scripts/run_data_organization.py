#!/usr/bin/env python3
"""
Main Control Script for Unified Data Organization and Automation Framework

This script serves as the primary entry point for the data organization system,
integrating the file crawler, ingester, and deduplicator into a coherent workflow.

Features:
- One-time or continuous monitoring of directories for file changes
- Automated ingestion of new and modified files
- Scheduled deduplication to optimize storage
- Comprehensive logging and reporting
- JSON status emission for the "thinking window"
"""

import os
import sys
import time
import json
import logging
import argparse
import datetime
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

# Import our component scripts (make them available for import)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import file_crawler
import file_ingester
import file_deduplicator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"data_organization_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("DataOrganization")

# Constants
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
STATE_DIR = os.path.join(PROJECT_ROOT, "state")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
STATUS_FILE = os.path.join(STATE_DIR, "system_status.json")


class DataOrganizationSystem:
    """Main class for controlling the data organization system."""
    
    def __init__(self, dry_run: bool = False):
        """Initialize the data organization system.
        
        Args:
            dry_run: If True, no actual file operations will be performed
        """
        self.dry_run = dry_run
        self.status = {
            "last_updated": datetime.datetime.now().isoformat(),
            "system_state": "initializing",
            "components": {
                "crawler": {"status": "idle", "last_run": None},
                "ingester": {"status": "idle", "last_run": None},
                "deduplicator": {"status": "idle", "last_run": None}
            },
            "statistics": {
                "files_processed": 0,
                "files_ingested": 0,
                "duplicates_found": 0,
                "space_saved_mb": 0
            },
            "errors": []
        }
        
        # Ensure required directories exist
        os.makedirs(CONFIG_DIR, exist_ok=True)
        os.makedirs(STATE_DIR, exist_ok=True)
        os.makedirs(REPORTS_DIR, exist_ok=True)
        
        logger.info(f"Data Organization System initialized. Dry run: {dry_run}")
        self._update_status("system_state", "ready")

    def _update_status(self, key: str, value: any) -> None:
        """Update a specific status field and save the status file."""
        keys = key.split('.')
        target = self.status
        
        # Navigate to the nested dictionary location
        for k in keys[:-1]:
            if k not in target:
                target[k] = {}
            target = target[k]
        
        # Set the value
        target[keys[-1]] = value
        self.status["last_updated"] = datetime.datetime.now().isoformat()
        
        # Save to file
        try:
            with open(STATUS_FILE, 'w') as f:
                json.dump(self.status, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to update status file: {e}")

    def run_crawler(self, once: bool = True) -> None:
        """Run the file crawler.
        
        Args:
            once: If True, run a single crawl cycle. If False, run continuously.
        """
        logger.info(f"Running file crawler (once: {once})")
        self._update_status("components.crawler.status", "running")
        
        try:
            crawler = file_crawler.FileCrawler()
            
            if once:
                crawler.run_once()
            else:
                # Start the crawler in a subprocess for continuous mode
                crawler_script = os.path.join(os.path.dirname(__file__), "file_crawler.py")
                cmd = [sys.executable, crawler_script]
                
                logger.info(f"Starting continuous crawler: {' '.join(cmd)}")
                subprocess.Popen(cmd)
                
            self._update_status("components.crawler.last_run", datetime.datetime.now().isoformat())
            self._update_status("components.crawler.status", "completed" if once else "running_continuous")
            
        except Exception as e:
            logger.error(f"Error running crawler: {e}")
            self._update_status("components.crawler.status", "error")
            self._update_status("errors", self.status["errors"] + [f"Crawler error: {str(e)}"])

    def run_ingester(self, category: Optional[str] = None, file_list: Optional[str] = None) -> None:
        """Run the file ingester.
        
        Args:
            category: Optional category to assign to ingested files
            file_list: Optional path to a file containing a list of files to ingest
        """
        logger.info(f"Running file ingester (category: {category}, file_list: {file_list})")
        self._update_status("components.ingester.status", "running")
        
        try:
            ingester = file_ingester.FileIngester(dry_run=self.dry_run)
            
            # Future: Add support for ingester's file list mode
            ingester.ingest_all()
            
            self._update_status("components.ingester.last_run", datetime.datetime.now().isoformat())
            self._update_status("components.ingester.status", "completed")
            self._update_status("statistics.files_ingested", 
                               self.status["statistics"]["files_ingested"] + ingester.stats["processed"])
            
        except Exception as e:
            logger.error(f"Error running ingester: {e}")
            self._update_status("components.ingester.status", "error")
            self._update_status("errors", self.status["errors"] + [f"Ingester error: {str(e)}"])

    def run_deduplicator(self) -> None:
        """Run the file deduplicator."""
        logger.info("Running file deduplicator")
        self._update_status("components.deduplicator.status", "running")
        
        try:
            deduplicator = file_deduplicator.FileDeduplicator(dry_run=self.dry_run)
            deduplicator.run()
            
            self._update_status("components.deduplicator.last_run", datetime.datetime.now().isoformat())
            self._update_status("components.deduplicator.status", "completed")
            self._update_status("statistics.duplicates_found", 
                               self.status["statistics"]["duplicates_found"] + deduplicator.stats["duplicate_files"])
            self._update_status("statistics.space_saved_mb", 
                               self.status["statistics"]["space_saved_mb"] + 
                               (deduplicator.stats["space_saved"] / (1024 * 1024)))
            
        except Exception as e:
            logger.error(f"Error running deduplicator: {e}")
            self._update_status("components.deduplicator.status", "error")
            self._update_status("errors", self.status["errors"] + [f"Deduplicator error: {str(e)}"])

    def run_full_workflow(self) -> None:
        """Run the complete workflow: crawl, ingest, deduplicate."""
        logger.info("Starting full workflow")
        self._update_status("system_state", "running_full_workflow")
        
        try:
            # Step 1: Crawl
            self.run_crawler(once=True)
            
            # Step 2: Ingest
            self.run_ingester()
            
            # Step 3: Deduplicate
            self.run_deduplicator()
            
            logger.info("Full workflow completed successfully")
            self._update_status("system_state", "ready")
            
        except Exception as e:
            logger.error(f"Error in full workflow: {e}")
            self._update_status("system_state", "error")
            self._update_status("errors", self.status["errors"] + [f"Workflow error: {str(e)}"])

    def run_thinking_window(self, port: int = 5000) -> None:
        """Start the 'thinking window' web service.
        
        This will provide a JSON endpoint for monitoring system status.
        
        Args:
            port: Port number for the web server
        """
        try:
            # Note: In a real implementation, this would start a Flask web server
            # For now, we'll just update the status
            logger.info(f"Thinking window would start on port {port} (not implemented yet)")
            self._update_status("thinking_window", {
                "status": "would_be_running",
                "port": port,
                "url": f"http://localhost:{port}/think"
            })
            
        except Exception as e:
            logger.error(f"Error starting thinking window: {e}")
            self._update_status("errors", self.status["errors"] + [f"Thinking window error: {str(e)}"])


def main():
    parser = argparse.ArgumentParser(description="Unified Data Organization and Automation Framework")
    parser.add_argument("--dry-run", action="store_true", help="Simulate file operations without making changes")
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Crawler command
    crawler_parser = subparsers.add_parser("crawler", help="Run the file crawler")
    crawler_parser.add_argument("--continuous", action="store_true", help="Run the crawler continuously")
    
    # Ingester command
    ingester_parser = subparsers.add_parser("ingester", help="Run the file ingester")
    ingester_parser.add_argument("--category", type=str, help="Category for ingested files")
    ingester_parser.add_argument("--file-list", type=str, help="Path to file list")
    
    # Deduplicator command
    deduplicator_parser = subparsers.add_parser("deduplicator", help="Run the file deduplicator")
    
    # Full workflow command
    subparsers.add_parser("full-workflow", help="Run the full workflow (crawl, ingest, deduplicate)")
    
    # Thinking window command
    thinking_parser = subparsers.add_parser("thinking-window", help="Start the thinking window web service")
    thinking_parser.add_argument("--port", type=int, default=5000, help="Port number for the web server")
    
    args = parser.parse_args()
    
    system = DataOrganizationSystem(dry_run=args.dry_run)
    
    if args.command == "crawler":
        system.run_crawler(once=not args.continuous)
    elif args.command == "ingester":
        system.run_ingester(category=args.category, file_list=args.file_list)
    elif args.command == "deduplicator":
        system.run_deduplicator()
    elif args.command == "full-workflow":
        system.run_full_workflow()
    elif args.command == "thinking-window":
        system.run_thinking_window(port=args.port)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
