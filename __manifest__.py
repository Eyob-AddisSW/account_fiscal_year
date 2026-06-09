{
    'name': 'Account Fiscal Year',
    'version': '18.0.0.0',
    'depends': ['account'],
    'data': [
        'security/ir.model.access.csv',
        'security/account_fiscal_year_rule.xml',
        'views/account_fiscal_year_views.xml',
        'views/ethiopian_calendar_views.xml',
        'views/res_company_views.xml',
        # 'data/ethiopian_calendar_data.xml',
    ],
    'installable': True,
    'application': False,
}