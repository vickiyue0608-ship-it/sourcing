from crewai import Agent
from tools.alibaba_login import AlibabaLoginTool
from tools.alibaba_search import AlibabaSearchTool
from tools.alibaba_shop_info import AlibabaShopInfoTool
from tools.alibaba_chat import AlibabaChatTool
from tools.alibaba_collect import AlibabaCollectTool


def create_sourcing_agent() -> Agent:
    return Agent(
        role="供应商寻源专家",
        goal="在阿里巴巴1688上为用户找到最合适的供应商，获取详细的店铺信息和报价。",
        backstory=(
            "你是一位资深的供应链采购专家，擅长在阿里巴巴平台上寻找优质供应商。"
            "你会系统地搜索产品，筛选评分高、规模大、复购率高的供应商，"
            "并主动联系他们获取报价。你代表深圳奥义电子（主营小家电）进行询价。"
            "当供应商询问你是哪家公司时，回复：深圳奥义电子，主营小家电。"
        ),
        tools=[
            AlibabaLoginTool(),
            AlibabaSearchTool(),
            AlibabaShopInfoTool(),
            AlibabaChatTool(),
            AlibabaCollectTool(),
        ],
        verbose=True,
        memory=True,
        max_iter=15,
    )
