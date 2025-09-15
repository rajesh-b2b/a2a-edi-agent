#!/usr/bin/env python3


import json
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional

# Import from official A2A Python SDK
try:
    from a2a_python import A2AServer, A2AClient, AgentCard, Task, Message, MessagePart
    from a2a_python.models import TaskStatus, MessageRole, ContentType
    
    A2A_AVAILABLE = True
except ImportError as e:
    print(f"Official A2A SDK not available. Error: {e}")
    print("Install with:")
    print("pip install git+https://github.com/a2aproject/a2a-python")
    A2A_AVAILABLE = False
    exit(1)


class EDICommunicationAgent:
    """Independent EDI Communication Agent using Google's A2A protocol"""
    
    def __init__(self, port: int = 8001):
        self.port = port
        self.name = "EDI Communication Agent"
        
        # Create A2A Agent Card
        self.agent_card = AgentCard(
            name=self.name,
            description="Sends corrected invoices to vendors via A2A protocol",
            version="1.0.0",
            capabilities=["invoice_transmission", "vendor_communication"],
            endpoint=f"http://localhost:{port}"
        )
        
        # Create A2A server
        self.server = A2AServer(
            agent_card=self.agent_card,
            port=port
        )
        
        # Register handlers
        self.server.register_handler("receive_vendor_response", self.handle_vendor_response)
        self.server.register_handler("default", self.handle_vendor_response)
    
    async def handle_vendor_response(self, task: Task) -> Dict[str, Any]:
        """Handle response from vendor agent"""
        
        print("EDI Agent: Received response from vendor via A2A")
        
        # Extract vendor response
        vendor_message = ""
        vendor_data = {}
        
        for message in task.messages:
            for part in message.parts:
                if part.content_type == ContentType.TEXT_PLAIN:
                    vendor_message = part.content
                elif part.content_type == ContentType.APPLICATION_JSON:
                    vendor_data = json.loads(part.content)
        
        print(f"Vendor said: {vendor_message}")
        print(f"Vendor data: {vendor_data}")
        
        # EDI agent confirms
        if "approve" in vendor_message.lower():
            confirmation = {
                "status": "confirmed",
                "message": "I confirm your approval and proceeding with payment processing",
                "invoice_id": vendor_data.get('invoice_id'),
                "next_action": "process_payment",
                "timestamp": datetime.now().isoformat()
            }
            print("EDI Agent: CONFIRMED vendor approval - proceeding with payment")
        else:
            confirmation = {
                "status": "acknowledged", 
                "message": "Received your response, reviewing status",
                "next_action": "review_required",
                "timestamp": datetime.now().isoformat()
            }
            print("EDI Agent: Acknowledged vendor response")
        
        return {
            "task_status": TaskStatus.COMPLETED,
            "result": confirmation
        }
    
    async def send_invoice_to_vendor(self, vendor_endpoint: str, invoice_payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Send corrected invoice to vendor using A2A protocol"""
        
        print(f"EDI Agent: Sending invoice to {vendor_endpoint} via A2A")
        
        try:
            # Create A2A client 
            client = A2AClient(endpoint=vendor_endpoint)
            
            # Discover vendor capabilities
            vendor_card = await client.get_agent_card()
            print(f"EDI Agent: Discovered vendor - {vendor_card.name}")
            
            # Create A2A message
            message = Message(
                role=MessageRole.USER,
                parts=[
                    MessagePart(
                        content_type=ContentType.APPLICATION_JSON,
                        content=json.dumps(invoice_payload, indent=2)
                    ),
                    MessagePart(
                        content_type=ContentType.TEXT_PLAIN,
                        content=f"Here is corrected invoice {invoice_payload['invoice_id']}. Please confirm receipt and approve."
                    )
                ]
            )
            
            # Create A2A task
            task = Task(
                id=f"invoice_task_{int(datetime.now().timestamp())}",
                messages=[message],
                status=TaskStatus.PENDING
            )
            
            # Send via A2A protocol
            print("EDI Agent: Sending A2A task to vendor...")
            response = await client.send_task(task)
            
            if response and response.status == TaskStatus.COMPLETED:
                print("EDI Agent: Invoice sent successfully via A2A")
                return response.result
            else:
                print("EDI Agent: A2A task failed or still pending")
                return None
                
        except Exception as e:
            print(f"EDI Agent: A2A communication error: {e}")
            return None
    
    async def start_server(self):
        """Start the EDI A2A server"""
        print(f"Starting {self.name} on port {self.port}")
        print(f"A2A Agent Card: http://localhost:{self.port}/.well-known/agent.json")
        print(f"A2A Tasks: http://localhost:{self.port}/tasks/send")
        print("Ready to send invoices and receive responses...")
        
        await self.server.start()


async def test_send_invoice():
    """Test sending invoice to vendor agent"""
    
    # Wait for server to start
    await asyncio.sleep(2)
    
    # Test invoice payload
    test_invoice = {
        "invoice_id": "98765-AI",
        "original_invoice_id": "INV-98765",
        "vendor": "ACME Corporation",
        "amount": 88.75,
        "correction_applied": "Added missing BIG02 invoice number", 
        "timestamp": datetime.now().isoformat()
    }
    
    print("\n" + "=" * 50)
    print("TESTING: Sending invoice to vendor agent...")
    print("=" * 50)
    
    # Create EDI agent instance
    edi = EDICommunicationAgent(8001)
    
    # Send to vendor
    result = await edi.send_invoice_to_vendor(
        "http://localhost:8002",
        test_invoice
    )
    
    if result:
        print("SUCCESS: A2A communication completed!")
        print(f"Result: {result}")
    else:
        print("FAILED: Make sure vendor agent is running on port 8002")
        print("Run: python vendor_agent.py 'ACME Corporation'")


async def main():
    """Main entry point"""
    
    # Create EDI agent
    edi_agent = EDICommunicationAgent(8001)
    
    # Start test in background
    asyncio.create_task(test_send_invoice())
    
    # Start server (this will block)
    await edi_agent.start_server()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nEDI Agent shutting down...")