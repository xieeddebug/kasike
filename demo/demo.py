from VectorBase import VectorStore
from utils import ReadFiles
from LLM import OpenAIChat
from Embeddings import OpenAIEmbedding

# 第一次运行：构建向量数据库
print("正在读取 AI_database 文件...")
docs = ReadFiles('../AI_database').get_content(max_token_len=600, cover_content=150)
print(f"文档分块完成，共 {len(docs)} 个块")

vector = VectorStore(docs)
embedding = OpenAIEmbedding()

print("正在生成向量...")
vector.get_vector(EmbeddingModel=embedding)
vector.persist(path='storage')
print("向量数据库已保存到 storage 目录")

# 之后运行可以直接加载
# vector = VectorStore()
# embedding = OpenAIEmbedding()
# vector.load_vector('./storage')
# print("向量数据库加载完成")

# 测试问题
question = '南京地铁S7号线的运营里程，在江苏省内已运营地铁长度中排第几？'

print(f"\n问题：{question}")
print("正在检索相关文档...")
content = vector.query(question, EmbeddingModel=embedding, k=5)
print(f"检索到 {len(content)} 个相关片段\n")

# 合并多个检索结果
combined_content = "\n\n---\n\n".join(content)

chat = OpenAIChat(model='DeepSeek')
answer = chat.chat(question, [], combined_content)
print(f"\n答案：{answer}")

