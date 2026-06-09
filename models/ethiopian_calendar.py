from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import datetime

ETHIOPIAN_MONTHS = [
    ('Meskerem', 'Meskerem'),
    ('Tikimt', 'Tikimt'),
    ('Hidar', 'Hidar'),
    ('Tahsas', 'Tahsas'),
    ('Tir', 'Tir'),
    ('Yakatit', 'Yakatit'),
    ('Maggabit', 'Maggabit'),
    ('Myazya', 'Myazya'),
    ('Ginbot', 'Ginbot'),
    ('Sene', 'Sene'),
    ('Hamle', 'Hamle'),
    ('Nehasse', 'Nehasse'),
]

class EthiopianCalendarMonth(models.Model):
    _name = "ethiopian.calendar.month"
    _description = "Ethiopian Calendar Month"
    _order = "date_from DESC"

    name = fields.Selection(ETHIOPIAN_MONTHS, string="Ethiopian Month", required=True)
    year = fields.Many2one('account.fiscal.year', string="Ethiopian Year", required=True)
    date_from = fields.Date(string="Gregorian Start Date", required=True)
    date_to = fields.Date(string="Gregorian End Date", required=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    @api.constrains('date_from', 'date_to', 'company_id')
    def _check_dates(self):
        for record in self:
            if record.date_to < record.date_from:
                raise ValidationError(_("End date must be greater than start date."))
            overlapping = self.search([
                ('id', '!=', record.id),
                ('company_id', '=', record.company_id.id),
                ('date_from', '<=', record.date_to),
                ('date_to', '>=', record.date_from),
            ])
            if overlapping:
                raise ValidationError(_("Overlapping Ethiopian month definitions are not allowed."))

    def name_get(self):
        result = []
        for record in self:
            year_name = record.year.name if record.year else ""
            result.append((record.id, f"{record.name} {year_name}".strip()))
        return result

    @api.model
    def _gregorian_to_ethiopian(self, greg_year, greg_month, greg_day):
        if greg_month <= 2:
            y = greg_year - 1
            m = greg_month + 12
        else:
            y = greg_year
            m = greg_month
        
        jd = (1461 * (y + 4800 + (m - 14) // 12)) // 4 + \
             (367 * (m - 2 - 12 * ((m - 14) // 12))) // 12 - \
             (3 * ((y + 4900 + (m - 14) // 12) // 100)) // 4 + \
             greg_day - 32075

        jd_eth = jd - 1723856
        r = jd_eth % 1461
        n = r % 365 + 365 * (r // 1460)
        eth_year = 4 * (jd_eth // 1461) + (r // 365) - (r // 1460)
        eth_month = n // 30 + 1
        eth_day = n % 30 + 1
        
        # Merge Pagume (13) into Nehasse (12)
        if eth_month == 13:
            eth_month = 12
            eth_day += 30
            
        return eth_year, eth_month, eth_day

    @api.model
    def _ethiopian_to_gregorian(self, y, m, d):
        jd_eth = (1461 * y) // 4 + 30 * m + d - 31 + 1723856
        j = jd_eth + 32044
        g = j // 146097
        dg = j % 146097
        c = ((dg // 36524) + 1) * 3 // 4
        dc = dg - c * 36524
        b = dc // 1461
        db = dc % 1461
        a = ((db // 365) + 1) * 3 // 4
        da = db - a * 365
        y_greg = g * 400 + c * 100 + b * 4 + a
        m_greg = (da * 5 + 308) // 153 - 2
        d_greg = da - (m_greg + 4) * 153 // 5 + 122
        Y = y_greg - 4800 + (m_greg + 2) // 12
        M = (m_greg + 2) % 12 + 1
        D = d_greg + 1
        return datetime.date(Y, M, D)

    @api.model
    def get_ethiopian_month(self, gregorian_date):
        if not gregorian_date:
            gregorian_date = fields.Date.today()
        else:
            gregorian_date = fields.Date.from_string(gregorian_date)
            
        month_record = self.search([
            ('date_from', '<=', gregorian_date),
            ('date_to', '>=', gregorian_date),
            ('company_id', 'in', (self.env.company.id, False))
        ], limit=1)
        
        if month_record:
            return {
                'name': month_record.name,
                'year': month_record.year.name if month_record.year else "",
                'date_from': month_record.date_from.strftime('%Y-%m-%d'),
                'date_to': month_record.date_to.strftime('%Y-%m-%d'),
            }
            
        eth_year, eth_month, eth_day = self._gregorian_to_ethiopian(
            gregorian_date.year, gregorian_date.month, gregorian_date.day
        )
        month_names = [m[0] for m in ETHIOPIAN_MONTHS]
        name = month_names[eth_month - 1] if 1 <= eth_month <= 12 else 'Unknown'
        
        date_from = self._ethiopian_to_gregorian(eth_year, eth_month, 1)
        if eth_month == 12:
            is_leap = (eth_year % 4 == 3)
            date_to = self._ethiopian_to_gregorian(eth_year, eth_month, 36 if is_leap else 35)
        else:
            date_to = self._ethiopian_to_gregorian(eth_year, eth_month, 30)
            
        return {
            'name': name,
            'year': eth_year,
            'date_from': date_from.strftime('%Y-%m-%d'),
            'date_to': date_to.strftime('%Y-%m-%d'),
        }

    @api.model
    def get_ethiopian_months_range(self, date_start, date_end):
        """ Get all Ethiopian months spanning between two Gregorian dates. """
        start_month = self.get_ethiopian_month(date_start)
        end_month = self.get_ethiopian_month(date_end)
        
        results = []
        curr_date = fields.Date.from_string(start_month['date_from'])
        end_date = fields.Date.from_string(end_month['date_to'])
        
        while curr_date <= end_date:
            eth_month = self.get_ethiopian_month(curr_date)
            if eth_month not in results:
                results.append(eth_month)
            # Advance to the first day of next Ethiopian month
            import datetime
            curr_date = fields.Date.from_string(eth_month['date_to']) + datetime.timedelta(days=1)
            
        return results

    @api.model
    def get_ethiopian_year(self, gregorian_date):
        """ Get boundaries for the entire Ethiopian Year containing the given Gregorian date. """
        if not gregorian_date:
            gregorian_date = fields.Date.today()
        else:
            gregorian_date = fields.Date.from_string(gregorian_date)
            
        month_record = self.search([
            ('date_from', '<=', gregorian_date),
            ('date_to', '>=', gregorian_date),
            ('company_id', 'in', (self.env.company.id, False))
        ], limit=1)

        if month_record and month_record.year:
            return {
                'year': month_record.year.name,
                'date_from': month_record.year.date_from.strftime('%Y-%m-%d'),
                'date_to': month_record.year.date_to.strftime('%Y-%m-%d'),
            }
            
        # Fallback
        eth_year, eth_month, eth_day = self._gregorian_to_ethiopian(
            gregorian_date.year, gregorian_date.month, gregorian_date.day
        )
        
        date_from = self._ethiopian_to_gregorian(eth_year, 1, 1).strftime('%Y-%m-%d')
        is_leap = (eth_year % 4 == 3)
        date_to = self._ethiopian_to_gregorian(eth_year, 12, 36 if is_leap else 35).strftime('%Y-%m-%d')
            
        return {
            'year': eth_year,
            'date_from': date_from,
            'date_to': date_to,
        }

    @api.model
    def get_ethiopian_date_string(self, gregorian_date):
        if not gregorian_date:
            return ""
        
        greg_date = fields.Date.from_string(gregorian_date)
        
        month_record = self.search([
            ('date_from', '<=', greg_date),
            ('date_to', '>=', greg_date),
            ('company_id', 'in', (self.env.company.id, False))
        ], limit=1)

        if month_record:
            eth_day = (greg_date - month_record.date_from).days + 1
            year_name = month_record.year.name if month_record.year else ""
            return f"{month_record.name} {eth_day}, {year_name}".strip()

        eth_year, eth_month, eth_day = self._gregorian_to_ethiopian(
            greg_date.year, greg_date.month, greg_date.day
        )
        
        month_names = [m[0] for m in ETHIOPIAN_MONTHS]
        name = month_names[eth_month - 1] if 1 <= eth_month <= 12 else 'Unknown'
        
        return f"{name} {eth_day}, {eth_year}"
