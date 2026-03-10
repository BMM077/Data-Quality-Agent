"""
Seed script — loads all 27 default DQ rules into the vector store.
Run once after setup: python scripts/seed_rules.py
"""

import sys, os, asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vector_db.chroma_client import ChromaClient

DEFAULT_RULES = [
    {"id":"r01","name":"CRD vs First ETD Gap Check","description":"Validate if the difference between CRD and First ETD is greater than 4 days.","category":"date_validation","severity":"high","logic_description":"CRD Cargo Ready Date must be at least 4 days before ETD. Gap less than 4 days is a violation.","keywords":["CRD","Cargo Ready Date","First ETD","ETD","gap","date difference"],"is_active":True},
    {"id":"r02","name":"ETD Passed but CLR Not Submitted","description":"Check if ETD has passed but CLR has not been submitted.","category":"document_compliance","severity":"critical","logic_description":"When ETD date is in the past, CLR status must not be empty, pending, or not submitted.","keywords":["ETD","CLR","CLR Status","submitted","customs release"],"is_active":True},
    {"id":"r03","name":"SBK POD Mismatch with CBK POD","description":"Validate if POD in SBK does not match Last POD in CBK.","category":"data_matching","severity":"high","logic_description":"Port of Discharge in Shipper Booking must match Last POD in Carrier Booking.","keywords":["POD","Port of Discharge","SBK POD","CBK POD","Last POD"],"is_active":True},
    {"id":"r04","name":"Missing Inland Transport Legs","description":"Detect CBKs with Port-to-Door or Door-to-Door missing inland/barge legs.","category":"booking_integrity","severity":"high","logic_description":"Transport type Port-to-Door or Door-to-Door requires inland transport or barge leg.","keywords":["Transport Type","Transport Mode","Inland","Barge","Door-to-Door","Port-to-Door"],"is_active":True},
    {"id":"r05","name":"Multiple Carrier Bookings for One SBK","description":"Identify SBKs linked to multiple CBKs where any CBK is partially accepted.","category":"booking_integrity","severity":"medium","logic_description":"One SBK should not link to multiple carrier bookings with partial acceptance.","keywords":["Shipper Booking Number","SBK","CBK","Carrier Booking","multiple","partial"],"is_active":True},
    {"id":"r06","name":"Late Shipper Booking Creation","description":"Check if SBK creation date is later than CRD minus 7 days.","category":"date_validation","severity":"medium","logic_description":"SBK must be created at least 7 days before Cargo Ready Date.","keywords":["SBK Creation Date","Booked Date","CRD","Cargo Ready Date","late booking"],"is_active":True},
    {"id":"r07","name":"Missing ETD for Confirmed CBK","description":"Identify confirmed CBKs that do not have an ETD value.","category":"missing_data","severity":"high","logic_description":"Carrier Booking with confirmed or accepted status must have ETD populated.","keywords":["CBK Status","Order Booking Status","ETD","confirmed","accepted"],"is_active":True},
    {"id":"r08","name":"Missing ATD for Confirmed CBK","description":"Detect confirmed CBKs where ATD is missing or ETD has passed.","category":"missing_data","severity":"high","logic_description":"When ETD has passed and CBK is confirmed, ATD must be present.","keywords":["ATD","Actual Time of Departure","ETD","CBK Status","confirmed"],"is_active":True},
    {"id":"r09","name":"ISF Not Sent Before Deadline","description":"Validate if ISF has not been sent before ETD minus 1 day.","category":"document_compliance","severity":"critical","logic_description":"Importer Security Filing must be sent at least 1 day before ETD.","keywords":["ISF","ISF Status","ISF Sent","ETD","deadline"],"is_active":True},
    {"id":"r10","name":"Missing Last Ocean ETD","description":"Detect records where Last Ocean ETD is missing.","category":"missing_data","severity":"medium","logic_description":"Last Ocean ETD field must not be empty.","keywords":["Last Ocean ETD","Ocean ETD"],"is_active":True},
    {"id":"r11","name":"SI Not Carrier Accepted Before ETD","description":"Check if SI status is Sent but not Carrier Accepted when ETD is reached.","category":"document_compliance","severity":"high","logic_description":"Shipping Instruction must reach Carrier Accepted status before ETD.","keywords":["SI Status","Shipping Instruction","Carrier Accepted","ETD"],"is_active":True},
    {"id":"r12","name":"CLR CBK SBK Association Mismatch","description":"Validate that SBK linked in CLR is also linked to the same CBK.","category":"data_matching","severity":"high","logic_description":"CLR must reference the same SBK as the CBK it is associated with.","keywords":["CLR","SBK","CBK","association","mismatch","CLR SBK"],"is_active":True},
    {"id":"r13","name":"SBK Stuffed but CLR Not Stuffed","description":"Identify cases where SBK state is Stuffed but related CLR is not Stuffed.","category":"data_matching","severity":"medium","logic_description":"SBK stuffed state should be reflected in CLR stuffed state.","keywords":["SBK State","SBK Status","CLR State","CLR Status","Stuffed"],"is_active":True},
    {"id":"r14","name":"Missing SCAC Code in SI","description":"Detect SI records where SCAC code is missing after status Sent or higher.","category":"missing_data","severity":"medium","logic_description":"Once SI is Sent, SCAC code must be populated.","keywords":["SCAC","SCAC Code","SI Status","Shipping Instruction"],"is_active":True},
    {"id":"r15","name":"SCAC Mismatch Between SI and CBK","description":"Validate if SCAC in SI differs from SCAC in CBK.","category":"data_matching","severity":"high","logic_description":"SCAC code in Shipping Instruction must match SCAC in Carrier Booking.","keywords":["SCAC","SI SCAC","CBK SCAC","mismatch"],"is_active":True},
    {"id":"r16","name":"Carrier Booking Without SI","description":"Identify CBKs with Carrier Accepted status that do not have an SI linked.","category":"booking_integrity","severity":"high","logic_description":"Accepted carrier bookings must have a Shipping Instruction linked.","keywords":["CBK Status","SI","Shipping Instruction","Carrier Accepted","linked"],"is_active":True},
    {"id":"r17","name":"STC Code Validation Based on FTZ Rules","description":"Validate STC code based on Place of Delivery according to FTZ rules.","category":"document_compliance","severity":"medium","logic_description":"FTZ delivery locations require STC code to be present.","keywords":["STC Code","STC","FTZ","Free Trade Zone","Place of Delivery"],"is_active":True},
    {"id":"r18","name":"ISF Accepted Before ETD minus 3 Days","description":"Ensure ISF acceptance happens before ETD minus 3 days.","category":"document_compliance","severity":"high","logic_description":"ISF must be accepted 3 days before ETD.","keywords":["ISF Accepted Date","ISF Acceptance","ETD","3 days"],"is_active":True},
    {"id":"r19","name":"ISF S1 Status Before ETD minus 1 Day","description":"Validate that ISF reaches S1 status before ETD minus 1 day.","category":"document_compliance","severity":"high","logic_description":"ISF must reach S1 status at least 1 day before ETD.","keywords":["ISF Status","ISF","S1","ETD"],"is_active":True},
    {"id":"r20","name":"ASN Acknowledgement Missing","description":"Detect CLR in Stuffed state where ASN acknowledgement is missing.","category":"document_compliance","severity":"medium","logic_description":"Stuffed CLR with EXW or FOB incoterms must have ASN acknowledgement.","keywords":["ASN","ASN Acknowledgement","CLR State","Stuffed","Incoterm","EXW","FOB"],"is_active":True},
    {"id":"r21","name":"Mandatory Documents Missing for SWB Workorder","description":"Identify SWB workorders where mandatory documents are missing.","category":"document_compliance","severity":"high","logic_description":"Sea Waybill workorders require all mandatory documents to be present.","keywords":["SWB","Sea Waybill","Workorder Type","Documents","Mandatory"],"is_active":True},
    {"id":"r22","name":"Missing Gate-In Date Before ETD","description":"Detect cases where Gate-In Date is missing when ETD minus 1 day is reached.","category":"missing_data","severity":"high","logic_description":"Gate-In date must be present by ETD minus 1 day.","keywords":["Gate-In Date","Gate In","GateIn","ETD"],"is_active":True},
    {"id":"r23","name":"SBK SCAC Mismatch with CBK","description":"Validate if SCAC code in SBK differs from SCAC in CBK.","category":"data_matching","severity":"high","logic_description":"SCAC in Shipper Booking must match SCAC in Carrier Booking.","keywords":["SBK SCAC","CBK SCAC","SCAC","mismatch"],"is_active":True},
    {"id":"r24","name":"SBK Missing SCAC Code","description":"Detect SBKs where SCAC code is missing.","category":"missing_data","severity":"medium","logic_description":"Shipper Booking must have SCAC code populated.","keywords":["SBK","Shipper Booking Number","SCAC","SCAC Code","missing"],"is_active":True},
    {"id":"r25","name":"CBK Missing SCAC Code","description":"Detect CBKs where SCAC code is missing.","category":"missing_data","severity":"medium","logic_description":"Carrier Booking must have SCAC code populated when accepted.","keywords":["CBK","Carrier Booking Number","SCAC","SCAC Code","missing"],"is_active":True},
    {"id":"r26","name":"Missing Requested ETD or ETA","description":"Identify records where Requested ETD or Requested ETA is missing.","category":"missing_data","severity":"low","logic_description":"Both Requested ETD and Requested ETA must be populated.","keywords":["Requested ETD","Requested ETA","missing"],"is_active":True},
    {"id":"r27","name":"SBK Without Carrier Booking","description":"Detect SBKs where CRD minus 15 days reached but no accepted CBK exists.","category":"booking_integrity","severity":"critical","logic_description":"15 days before CRD, a carrier booking must exist and be accepted.","keywords":["SBK","CBK","CRD","Cargo Ready Date","no booking","15 days"],"is_active":True},
]


async def seed():
    client = ChromaClient()
    await client.initialize()
    existing = await client.list_rules()
    existing_ids = {r["id"] for r in existing}
    seeded = 0
    for rule in DEFAULT_RULES:
        await client.upsert_rule(rule)
        flag = "Updated" if rule["id"] in existing_ids else "Seeded "
        print(f"  {flag}: {rule['id']} — {rule['name']}")
        if rule["id"] not in existing_ids:
            seeded += 1
    print(f"\nDone. {seeded} new rules added. {len(DEFAULT_RULES)} total rules in store.")


if __name__ == "__main__":
    asyncio.run(seed())
