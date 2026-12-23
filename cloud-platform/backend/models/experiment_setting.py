from models import db


class ExperimentSetting(db.Model):
    """实验配置键值表——存储可动态调整的实验参数"""
    __tablename__ = 'experiment_settings'

    key = db.Column(db.String(100), primary_key=True)
    value = db.Column(db.Text, nullable=False)  # JSON 字符串或简单值

    @staticmethod
    def get(key, default=None):
        """获取配置值"""
        setting = ExperimentSetting.query.get(key)
        return setting.value if setting else default

    @staticmethod
    def set(key, value):
        """设置配置值"""
        setting = ExperimentSetting.query.get(key)
        if setting:
            setting.value = value
        else:
            setting = ExperimentSetting(key=key, value=value)
            db.session.add(setting)
        db.session.commit()
