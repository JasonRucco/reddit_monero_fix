import requests
import asyncio
import threading
import queue
import time
import uuid
from requests.auth import HTTPDigestAuth
from typing import Dict, Any, Optional

class WalletRPC:
    def __init__(self, host='monero-wallet-rpc', port=18082, user="pup", passwd="pup"):
        self.url = f'http://{host}:{port}/json_rpc'
        self.headers = {'Content-Type': 'application/json'}
        self.user = user
        self.passwd = passwd
        self.transaction_queue = queue.Queue()
        self.processing_thread = None
        self.transaction_store = {}  # In-memory storage for transaction status
        self._start_processing_thread()

    def _start_processing_thread(self):
        """Start background thread for processing transactions"""
        if self.processing_thread is None or not self.processing_thread.is_alive():
            self.processing_thread = threading.Thread(target=self._process_transaction_queue, daemon=True)
            self.processing_thread.start()

    def _process_transaction_queue(self):
        """Background thread that processes transactions from the queue"""
        while True:
            try:
                # Get transaction from queue (blocking)
                transaction_data = self.transaction_queue.get(timeout=1)
                
                # Update status to processing
                transaction_id = transaction_data['id']
                self.transaction_store[transaction_id] = {
                    **transaction_data,
                    'status': 'processing',
                    'processing_start': time.time()
                }
                
                # Process the transaction
                try:
                    result = self._execute_transfer_sync(
                        transaction_data['subaddr_index'],
                        transaction_data['destination'],
                        transaction_data['amount'],
                        transaction_data['priority']
                    )
                    
                    # Store successful result
                    self.transaction_store[transaction_id].update({
                        'result': result,
                        'status': 'completed',
                        'completed_at': time.time()
                    })
                    
                except Exception as e:
                    # Store error result
                    self.transaction_store[transaction_id].update({
                        'result': {'error': str(e)},
                        'status': 'failed',
                        'failed_at': time.time(),
                        'error_message': str(e)
                    })
                
                # Mark task as done
                self.transaction_queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                print(f"Error in transaction processing thread: {e}")
                time.sleep(1)

    def create_address(self, label=None):
        payload = {
            "jsonrpc": "2.0",
            "id": "0",
            "method": "create_address",
            "params": {
                "account_index": 0,
                "label": label if label is not None else "USER_ADDRESS"
            }
        }
        response = requests.post(self.url, json=payload, headers=self.headers, auth=HTTPDigestAuth(self.user, self.passwd))
        response.raise_for_status()
        return response.json().get("result", {})

    def list_subaddresses(self):
        payload = {
            "jsonrpc": "2.0",
            "id": "0",
            "method": "get_address",
        }
        response = requests.post(self.url, json=payload, headers=self.headers, auth=HTTPDigestAuth(self.user, self.passwd))
        response.raise_for_status()
        return response.json().get("result", {}).get("addresses", [])

    def get_balance(self, address: int):
        payload = {
            "jsonrpc": "2.0",
            "id": "0",
            "method": "get_balance",
            "params": {
                "account_index": 0,
                "address_indices": [address]
            }
        }

        response = requests.post(
            self.url,
            json=payload,
            headers=self.headers,
            auth=HTTPDigestAuth(self.user, self.passwd)
        )
        response.raise_for_status()
        result = response.json().get("result", {})

        simplified = []
        for entry in result.get("per_subaddress", []):
            simplified.append({
                "index": entry.get("address_index"),
                "label": entry.get("label"),
                "balance": entry.get("balance"),
                "unlocked_balance": entry.get("unlocked_balance")
            })

        return simplified

    def _execute_transfer_sync(self, subaddr_index, destination, amount, priority=0):
        """Synchronous transfer execution (used by background thread)"""
        if priority not in range(0, 5):
            raise ValueError("Priority must be between 0-4")

        payload = {
            "jsonrpc": "2.0",
            "id": "0",
            "method": "transfer_split",
            "params": {
                "destinations": [{
                    "unlock_time": 0,
                    "amount": int(amount * 1e12),
                    "address": str(destination)
                }],
                "subaddr_indices": [int(subaddr_index)],
                "priority": int(priority),
                "get_tx_key": True,
                "do_not_relay": False,
                "get_tx_hex": False
            }
        }

        try:
            response = requests.post(
                self.url,
                json=payload,
                headers=self.headers,
                auth=HTTPDigestAuth(self.user, self.passwd),
                timeout=30  # Increased timeout for transactions
            )
            response.raise_for_status()
            json_response = response.json()

            if "error" in json_response:
                raise RuntimeError(f"RPC error: {json_response['error']}")

            return json_response.get("result", {})

        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Request failed: {str(e)}")

    def transfer(self, subaddr_index, destination, amount, priority=0):
        """
        Original synchronous transfer method - now uses optimized approach
        """
        return self.transfer_split_optimized(subaddr_index, destination, amount, priority)

    def transfer_async(self, subaddr_index, destination, amount, priority=0):
        """
        Asynchronous transfer - adds transaction to queue and returns immediately
        Returns a transaction ID that can be used to check status
        """
        transaction_id = str(uuid.uuid4())
        
        transaction_data = {
            'id': transaction_id,
            'subaddr_index': subaddr_index,
            'destination': destination,
            'amount': amount,
            'priority': priority,
            'status': 'queued',
            'timestamp': time.time()
        }
        
        # Store in transaction store
        self.transaction_store[transaction_id] = transaction_data
        
        # Add to queue
        self.transaction_queue.put(transaction_data)
        
        return {
            'transaction_id': transaction_id,
            'status': 'queued',
            'message': 'Transaction queued for processing',
            'queue_position': self.transaction_queue.qsize()
        }

    def get_transaction_status(self, transaction_id):
        """
        Check the status of a queued transaction
        """
        if transaction_id not in self.transaction_store:
            return {'status': 'not_found', 'message': 'Transaction not found'}
        
        transaction = self.transaction_store[transaction_id]
        return {
            'transaction_id': transaction_id,
            'status': transaction['status'],
            'timestamp': transaction['timestamp'],
            'result': transaction.get('result'),
            'error_message': transaction.get('error_message')
        }

    def transfer_split_optimized(self, subaddr_index, destination, amount, priority=0):
        """
        Optimized transfer using transfer_split with minimal locking
        """
        if priority not in range(0, 5):
            raise ValueError("Priority must be between 0-4")

        payload = {
            "jsonrpc": "2.0",
            "id": "0",
            "method": "transfer_split",
            "params": {
                "destinations": [{
                    "unlock_time": 0,
                    "amount": int(amount * 1e12),
                    "address": str(destination)
                }],
                "subaddr_indices": [int(subaddr_index)],
                "priority": int(priority),
                "get_tx_key": True,
                "do_not_relay": False,
                "get_tx_hex": False,
                "new_algorithm": True  # Use new algorithm for better performance
            }
        }

        try:
            response = requests.post(
                self.url,
                json=payload,
                headers=self.headers,
                auth=HTTPDigestAuth(self.user, self.passwd),
                timeout=30
            )
            response.raise_for_status()
            json_response = response.json()

            if "error" in json_response:
                raise RuntimeError(f"RPC error: {json_response['error']}")

            return json_response.get("result", {})

        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Request failed: {str(e)}")



# Example usage:
# rpc = WalletRPC()
# rpc.create_subaddress(0, label='Savings')
# rpc.list_subaddresses(0)
# rpc.make_transaction_from_subaddress(0, 1, '44AFFq5kSiGBoZ...', 0.5)
