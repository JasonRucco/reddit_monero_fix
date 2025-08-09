# Monero-WalletManager

A FastAPI-based web service for managing Monero cryptocurrency wallets through RPC interface.

## Overview

This project provides a REST API interface for Monero wallet management, allowing you to:
- Create and manage subaddresses
- Check balances
- Make transfers (synchronous and asynchronous)
- Handle multiple users with individual subaddresses

## Key Features

- **Asynchronous Transaction Processing**: Queue-based system to prevent wallet blocking
- **Multiple Transfer Methods**: Synchronous, asynchronous, and optimized transfers
- **Docker Support**: Containerized deployment
- **REST API**: Clean HTTP interface for wallet operations

## Problem Solved: Wallet Blocking During Transactions

### The Issue
Monero's `monero-wallet-rpc` locks the entire wallet during transaction processing, causing:
- 10-20 minute blocking periods after each transaction
- Inability to process other transactions during confirmation
- Poor user experience for high-frequency operations

### Solutions Implemented

#### 1. Asynchronous Transaction Queue
- **Endpoint**: `POST /transfer/async`
- **Benefits**: Returns immediately, processes transactions in background
- **Usage**: Perfect for high-frequency operations

#### 2. Optimized Transfer Method
- **Endpoint**: `POST /transfer/optimized`
- **Benefits**: Uses `transfer_split` with new algorithm for minimal locking
- **Usage**: Better performance for single transactions

#### 3. Transaction Status Tracking
- **Endpoint**: `GET /transaction/status/{transaction_id}`
- **Benefits**: Monitor transaction progress without blocking

## API Endpoints

### Core Operations
- `GET /accounts/` - List all subaddresses
- `GET /create_address/{label}` - Create new address with label
- `GET /address/by_label/{label}` - Find address by label
- `GET /address/by_address/{address}` - Find address by address
- `GET /get_balance/{address}` - Get balance for address index

### Transfer Operations
- `POST /transfer/` - Synchronous transfer (may block wallet)
- `POST /transfer/async` - Asynchronous transfer (returns immediately)
- `POST /transfer/optimized` - Optimized transfer (minimal locking)
- `GET /transaction/status/{transaction_id}` - Check transaction status

## Quick Start

### Using Docker
```bash
# Build and run
docker build -t monero-wallet-manager .
docker run -p 8080:8080 monero-wallet-manager
```

### Using Python
```bash
# Install dependencies
pip install -r requirements.txt

# Run the service
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Usage Examples

### Asynchronous Transfer (Recommended)
```bash
# Start transfer (returns immediately)
curl -X POST "http://localhost:8000/transfer/async" \
  -H "Content-Type: application/json" \
  -d '{
    "subaddr_index": 0,
    "dest_address": "BcxGEgVzNFvVmX6LJyXDYG5cgRqTS4eKeKi1wPGyGkmB8gZTSwtdvDJDAY4ViwRHYUSi3usjr1oqgA5Bx7V94Vy2LJ5kCdZ",
    "amount": 1,
    "priority": 3
  }'

# Check status
curl "http://localhost:8000/transaction/status/{transaction_id}"
```

### Synchronous Transfer (Legacy)
```bash
curl -X POST "http://localhost:8000/transfer/" \
  -H "Content-Type: application/json" \
  -d '{
    "subaddr_index": 0,
    "dest_address": "BcxGEgVzNFvVmX6LJyXDYG5cgRqTS4eKeKi1wPGyGkmB8gZTSwtdvDJDAY4ViwRHYUSi3usjr1oqgA5Bx7V94Vy2LJ5kCdZ",
    "amount": 1,
    "priority": 3
  }'
```

## Architecture

### Transaction Processing Flow
1. **Async Transfer**: Request → Queue → Background Processing → Status Update
2. **Sync Transfer**: Request → Direct Processing → Response
3. **Optimized Transfer**: Request → Optimized Processing → Response

### Queue System
- In-memory transaction queue (can be replaced with Redis/database)
- Background processing thread
- Transaction status tracking
- Error handling and retry logic

## Configuration

### Environment Variables
- `MONERO_RPC_HOST`: Monero wallet RPC host (default: monero-wallet-rpc)
- `MONERO_RPC_PORT`: Monero wallet RPC port (default: 18082)
- `MONERO_RPC_USER`: RPC username (default: pup)
- `MONERO_RPC_PASS`: RPC password (default: pup)

### Docker Configuration
The Dockerfile sets up:
- Debian Bookworm slim base
- Python 3 environment
- Non-root user (rpcmanager)
- Port 8080 exposure

## Development

### Project Structure
```
Monero-WalletManager/
├── main.py                 # FastAPI application entry point
├── requirements.txt        # Python dependencies
├── Dockerfile             # Container configuration
├── test_main.http         # API test examples
├── WalletManager/
│   └── Monero/
│       ├── __init__.py
│       ├── walletManager.py    # API routes
│       └── RpcManager.py       # RPC communication
```

### Testing
Use the provided `test_main.http` file for testing API endpoints.

## Production Considerations

1. **Database Integration**: Replace in-memory storage with Redis or database
2. **Monitoring**: Add logging and metrics
3. **Security**: Implement proper authentication and authorization
4. **Scaling**: Consider multiple wallet instances for high load
5. **Backup**: Implement wallet backup strategies

## Troubleshooting

### Common Issues
1. **Wallet RPC Connection**: Ensure monero-wallet-rpc is running and accessible
2. **Transaction Failures**: Check wallet balance and address validity
3. **Queue Blocking**: Monitor queue size and processing thread health

### Performance Tips
1. Use async transfers for high-frequency operations
2. Monitor transaction queue size
3. Implement proper error handling
4. Consider using multiple wallet instances for load balancing
