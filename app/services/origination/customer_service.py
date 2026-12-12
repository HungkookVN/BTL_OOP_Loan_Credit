"""UC01- Đăng ký khách hàng và tài sản đảm bảo"""

from datetime import date
from decimal import Decimal


from app.domain.common.employee import Employee
from app.domain.origination.collateral import Collateral, RealEstate,Vehicle,SavingsDeposit
from app.domain.origination.customer import Customer,IndividualCustomer,CorporateCustomer
from app.repositories.base import IRepository
from app.domain.common.exceptions import InvalidCustomerError


class CustomerService:
    """Nghiệp vụ khách hàng và tài sản"""

    def __init__(self, customer_repo:IRepository,collateral_repo:IRepository) -> None:
        self.__customers=customer_repo
        self.__collaterals=collateral_repo

    def register_individual(self, by:Employee, full_name:str, phone:str, monthly_income:Decimal,
                            existing_debt:Decimal, national_id:str, date_of_birth:date, occupation:str, as_of:date)->IndividualCustomer:
        by.require("create_customer")
        for c in self.__customers.find_all():
            if isinstance(c, IndividualCustomer) and c.national_id==national_id:
                raise InvalidCustomerError(f"CCCD {national_id} đã được đăng kí cho khách {c.customer_id}")
        customer_id= self.__customers.next_id("KH")
        customer=IndividualCustomer(customer_id,full_name,phone,monthly_income,existing_debt,national_id,date_of_birth,occupation)
        customer.check_age_eligible(as_of)
        self.__customers.save(customer)
        return customer

    def register_corporate(self,by:Employee, full_name:str, phone:str, monthly_income:Decimal,existing_debt:Decimal,
                           tax_code:str, representative:str, annual_revenue:Decimal)->CorporateCustomer:

        by.require("create_customer")   
        for c in self.__customers.find_all():
            if isinstance(c,CorporateCustomer) and c.tax_code==tax_code:
                raise InvalidCustomerError(f"Mã số thuế {tax_code} đã được đăng kí cho doanh nghiệp {c.customer_id}")
        customer_id=self.__customers.next_id("KH")
        customer=CorporateCustomer(customer_id,full_name,phone,monthly_income,existing_debt,tax_code,representative,annual_revenue)
        self.__customers.save(customer)
        return customer
    def get_customer(self, customer_id: str) ->Customer:
        return self.__customers.find(customer_id)

    def add_real_estate(self, by:Employee, owner_id:str, market_value:Decimal, certificate_no:str, area_m2:float, location:str)-> RealEstate:
        by.require("create_collateral")
        self.get_customer(owner_id)
        id=self.__collaterals.next_id("TS") 
        realestate=RealEstate(id,owner_id,market_value,certificate_no,area_m2,location)
        self.__collaterals.save(realestate)
        return realestate

    def add_vehicle(self,by:Employee, owner_id: str, market_value:Decimal, plate_no:str, manufacture_year:int)->Vehicle:
        by.require("create_collateral")
        self.get_customer(owner_id)
        id=self.__collaterals.next_id("TS")
        vehicle=Vehicle(id,owner_id,market_value,plate_no,manufacture_year)
        self.__collaterals.save(vehicle)
        return vehicle

    def add_savings_deposit(self, by:Employee,owner_id:str, market_value:Decimal,book_no:str,term_months:int)-> SavingsDeposit:
        by.require("create_collateral")
        self.get_customer(owner_id)
        id=self.__collaterals.next_id("TS")
        savingsdeposit=SavingsDeposit(id,owner_id,market_value,book_no,term_months)
        self.__collaterals.save(savingsdeposit)
        return savingsdeposit

    def collaterals_of(self,owner_id:str)->list[Collateral]:
        result=[]
        for c in self.__collaterals.find_all():
            if c.owner_id==owner_id:
                result.append(c)
        return result

    def get_collateral(self,collateral_id:str)-> Collateral:
        return self.__collaterals.find(collateral_id)
